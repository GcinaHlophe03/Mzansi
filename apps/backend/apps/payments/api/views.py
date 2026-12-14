import logging
from decimal import Decimal, InvalidOperation
from uuid import UUID

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.bookings.exceptions import BookingError
from apps.carts.models import Cart
from apps.checkout.models import CheckoutSession
from apps.inventory.exceptions import InventoryError
from apps.payments.models import Payment, PaymentWebhookEvent
from apps.payments.services.payment_service import get_gateway, mark_payment_paid

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def payfast_notify(request):
    try:
        gateway = get_gateway("PAYFAST")
    except ValueError:
        return HttpResponse(status=503)

    if request.content_type != "application/x-www-form-urlencoded":
        return HttpResponse(status=415)
    fields = request.POST
    if any(len(values) != 1 for _, values in fields.lists()):
        return HttpResponse(status=400)
    encoded = gateway.verify_signature(fields)
    if encoded is None:
        return HttpResponse(status=400)
    try:
        payment_id = UUID(fields["m_payment_id"])
        gross = Decimal(fields["amount_gross"])
        reference = fields["pf_payment_id"]
        event_status = fields["payment_status"]
    except (KeyError, ValueError, InvalidOperation):
        return HttpResponse(status=400)

    if (
        fields.get("merchant_id") != gateway.merchant_id
        or not gross.is_finite()
        or not reference.isascii()
        or not reference.isdigit()
        or len(reference) > 100
    ):
        return HttpResponse(status=400)

    payment = Payment.objects.filter(pk=payment_id, provider="PAYFAST", currency="ZAR").first()
    if payment is None or gross != payment.amount:
        return HttpResponse(status=400)
    try:
        confirmed = gateway.confirm_notification(encoded)
    except OSError:
        logger.warning("Payfast notification validation is unavailable")
        return HttpResponse(status=503)
    if not confirmed:
        return HttpResponse(status=400)
    if event_status != "COMPLETE":
        return HttpResponse(status=200)

    with transaction.atomic():
        event, _ = PaymentWebhookEvent.objects.get_or_create(
            provider="PAYFAST",
            provider_event_id=reference,
            defaults={
                "event_type": event_status,
                "payload": {"payment_id": str(payment_id), "amount": str(gross)},
            },
        )
        if event.payload["payment_id"] != str(payment_id):
            return HttpResponse(status=409)
        if event.processed:
            return HttpResponse(status=200)

        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if payment.status != Payment.Status.PENDING:
            logger.error("Payfast settlement requires reconciliation for payment %s", payment_id)
            return HttpResponse(status=409)
        session = CheckoutSession.objects.select_for_update().get(order_id=payment.order_id)
        if session.expires_at <= timezone.now():
            logger.error("Payfast settled expired checkout %s", session.pk)
            return HttpResponse(status=409)
        try:
            mark_payment_paid(payment=payment, provider_reference=reference)
        except (BookingError, InventoryError, ValueError):
            logger.exception("Payfast settlement requires reconciliation for payment %s", payment_id)
            return HttpResponse(status=409)
        payment.attempts.filter(attempt_number=1).update(
            provider_reference=reference,
            status=Payment.Status.PAID,
        )
        session.status = CheckoutSession.Status.COMPLETED
        session.save(update_fields=["status", "updated_at"])
        Cart.objects.filter(pk=session.cart_id, status=Cart.Status.ACTIVE).update(
            status=Cart.Status.CONVERTED,
            updated_at=timezone.now(),
        )
        event.processed = True
        event.save(update_fields=["processed"])
    return HttpResponse(status=200)
