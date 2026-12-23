import hmac
import json
import re
from django.utils import timezone
from apps.carts.models import Cart
from apps.subscriptions.services.paystack_billing import settle_monthly
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.checkout.models import CheckoutSession
from apps.orders.models import Order
from apps.payments.models import Payment, PaymentWebhookEvent
from apps.payments.providers.paystack import PaystackError, PaystackGateway
from apps.payments.services.payment_service import mark_payment_paid


@csrf_exempt
@require_POST
def paystack_webhook(request):
    key = settings.PAYSTACK_SECRET_KEY
    if not key:
        return HttpResponse(status=503)
    signature = request.headers.get("x-paystack-signature", "")
    expected = hmac.digest(key.encode(), request.body, "sha512").hex()
    if not hmac.compare_digest(expected.encode(), signature.encode()):
        return HttpResponse(status=403)

    try:
        event = json.loads(request.body)
        if event["event"] != "charge.success":
            return HttpResponse()
        reference = event["data"]["reference"]
        if not isinstance(reference, str) or not re.fullmatch(r"[A-Za-z0-9_.=-]{1,200}", reference):
            return HttpResponse(status=400)
        charge_id = event["data"]["id"]
        if type(charge_id) is not int or charge_id <= 0:
            return HttpResponse(status=400)
    except (KeyError, ValueError, TypeError):
        return HttpResponse(status=400)

    if PaymentWebhookEvent.objects.filter(
        provider="PAYSTACK", processed=True,
        provider_event_id__in=[str(charge_id), f"subscription:{'sandbox' if settings.PAYFAST_SANDBOX else 'live'}:{charge_id}"],
    ).exists():
        return HttpResponse()
    try:
        charge = PaystackGateway().request("transaction/verify/" + reference)
        if not (isinstance(charge, dict) and charge.get("status") == "success"
                and charge.get("reference") == reference and charge.get("id") == charge_id
                and charge.get("currency") == "ZAR" and type(charge.get("amount")) is int
                and charge.get("domain") == ("test" if settings.PAYFAST_SANDBOX else "live")):
            return HttpResponse(status=409)
        if settle_monthly(charge):
            return HttpResponse()
    except PaystackError:
        return HttpResponse(status=503)
    except (ValueError, TypeError):
        return HttpResponse(status=409)
    try:
        payment_id = UUID(reference)
    except ValueError:
        return HttpResponse()
    payments = Payment.objects.filter(pk=payment_id, provider="PAYSTACK", provider_reference=reference)
    if not payments.exists():
        return HttpResponse()
    with transaction.atomic():
        payment = payments.select_for_update().select_related("order").get()
        if payment.status != Payment.Status.PENDING:
            return HttpResponse()
        session = CheckoutSession.objects.select_for_update().get(order=payment.order)
        if session.expires_at <= timezone.now() or session.status != CheckoutSession.Status.AWAITING_PAYMENT:
            return HttpResponse(status=409)
        order = payment.order
        if not (
            charge["currency"] == payment.currency == order.currency
            and charge["amount"] == payment.amount * 100 == order.total_amount * 100
            and order.status == Order.Status.PENDING
            and order.payment_status == Order.PaymentStatus.PENDING
        ):
            return HttpResponse(status=409)

        _, created = PaymentWebhookEvent.objects.get_or_create(
            provider="PAYSTACK", provider_event_id=str(charge_id),
            defaults={
                "event_type": "charge.success",
                "payload": {"reference": reference},
                "processed": True,
            },
        )
        if created:
            mark_payment_paid(payment=payment)
            session.status = CheckoutSession.Status.COMPLETED
            session.save(update_fields=["status", "updated_at"])
            Cart.objects.filter(pk=session.cart_id, status=Cart.Status.ACTIVE).update(
                status=Cart.Status.CONVERTED, updated_at=timezone.now(),
            )
            payment.attempts.filter(provider_reference=reference).update(status="PAID")
    return HttpResponse()
