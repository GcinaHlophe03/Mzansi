import logging
from calendar import monthrange
from datetime import datetime, time, timedelta
from hashlib import md5
from json import loads
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.payments.providers.paystack import available
from apps.subscriptions.services.eft import recipient
from apps.payments.models import PaymentWebhookEvent
from apps.payments.providers.payfast import NoRedirect, encode_fields, signature
from apps.payments.services.payment_service import get_gateway
from apps.subscriptions.models import PayfastMandate, SubscriptionEvent, SubscriptionPlan, VendorSubscription
from apps.subscriptions.services.subscription_service import change_subscription
from apps.vendors.models import Vendor

logger = logging.getLogger(__name__)
SA = ZoneInfo("Africa/Johannesburg")


def next_month(day, billing_day):
    year, month = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
    return day.replace(year=year, month=month, day=min(billing_day, monthrange(year, month)[1]))


def billing_configuration_status():
    if settings.PAYSTACK_SECRET_KEY:
        return "AVAILABLE" if available() else "PAYSTACK_MODE_MISMATCH"
    if not settings.PAYFAST_BUSINESS_BILLING_ENABLED:
        return "BUSINESS_BILLING_DISABLED"
    if not settings.PAYFAST_ENABLED:
        return "PAYFAST_DISABLED"
    try:
        get_gateway("PAYFAST")
    except ValueError:
        return "PAYFAST_CONFIGURATION_INCOMPLETE"
    return "AVAILABLE"


def monthly_plans():
    if not recipient() and billing_configuration_status() != "AVAILABLE":
        return SubscriptionPlan.objects.none()
    codes = [code.strip() for code in settings.PAYFAST_BUSINESS_PLAN_CODES if code.strip()]
    if not codes and settings.PAYFAST_BUSINESS_PLAN_CODE:
        codes = [settings.PAYFAST_BUSINESS_PLAN_CODE]
    if not codes:
        codes = ["DIRECTORY_BASIC", "DIRECTORY_GROWTH", "DIRECTORY_PREMIUM"]
    return SubscriptionPlan.objects.filter(
        code__in=codes, is_active=True, is_public=True, is_default=False,
        billing_model=SubscriptionPlan.BillingModel.FLAT, currency="ZAR", monthly_price__gt=0,
    )


def checkout_form(mandate, email):
    gateway = get_gateway("PAYFAST")
    url = settings.WEB_URL.rstrip("/") + "/dashboard/business/?billing=return"
    amount = format(mandate.amount, ".2f")
    fields = {
        "merchant_id": gateway.merchant_id,
        "merchant_key": settings.PAYFAST_MERCHANT_KEY,
        "return_url": url,
        "cancel_url": settings.WEB_URL.rstrip("/") + "/dashboard/business/?billing=cancelled",
        "notify_url": settings.PUBLIC_API_URL.rstrip("/") + reverse("v1:directory-payfast-billing-notify"),
        "email_address": email,
        "m_payment_id": str(mandate.pk),
        "amount": amount,
        "item_name": ("Mzansi " + mandate.plan.name)[:100],
        "subscription_type": "1",
        "billing_date": mandate.first_renewal.isoformat(),
        "recurring_amount": amount,
        "frequency": "3",
        "cycles": "0",
    }
    fields = {key: value.strip() for key, value in fields.items()}
    fields["signature"] = signature(encode_fields(fields.items()))
    return {"url": f"{gateway.origin}/eng/process", "method": "POST", "fields": fields}


def cancel_at_payfast(token):
    headers = {
        "merchant-id": settings.PAYFAST_MERCHANT_ID,
        "version": "v1",
        "timestamp": timezone.now().astimezone(SA).strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    headers["signature"] = signature_for_api(headers)
    url = f"https://api.payfast.co.za/subscriptions/{token}/cancel"
    if settings.PAYFAST_SANDBOX:
        url += "?testing=true"
    request = Request(url, headers=headers, method="PUT")
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            http_status = response.status
            data = loads(response.read(16384))
    except HTTPError as error:
        logger.warning("Payfast subscription cancellation returned HTTP %s", error.code)
        return False
    except (OSError, ValueError) as error:
        logger.warning("Payfast subscription cancellation response unavailable (%s)", type(error).__name__)
        return False

    # Payfast's SDK uses the status field; the numeric code can be absent.
    confirmed = (
        200 <= http_status < 300
        and isinstance(data, dict)
        and data.get("status") == "success"
        and data.get("code", 200) in (200, "200")
    )
    if not confirmed:
        logger.warning("Payfast subscription cancellation not confirmed in HTTP %s response", http_status)
    return confirmed


def signature_for_api(headers):
    fields = {**headers, "passphrase": settings.PAYFAST_PASSPHRASE}
    return md5(encode_fields(sorted(fields.items())).encode(), usedforsecurity=False).hexdigest()


@transaction.atomic
def record_charge(mandate_id, reference, token, gross):
    mandate = PayfastMandate.objects.select_related("plan").get(pk=mandate_id)
    provider = "PAYSTACK" if mandate.paystack_plan else "PAYFAST"
    if mandate.eft_reference:
        if not mandate.eft_reviewed_by_id or mandate.eft_reference != reference or gross != mandate.amount:
            raise ValueError("Unverified transfer.")
        provider = "EFT"
    Vendor.objects.select_for_update().get(pk=mandate.vendor_id)
    mandate.refresh_from_db()
    if mandate.sandbox and PayfastMandate.objects.filter(
        vendor_id=mandate.vendor_id, sandbox=False, eft_reference__isnull=False,
        subscription__is_current=True, subscription__current_period_end__gt=timezone.now(),
    ).exists():
        raise ValueError("A test payment cannot replace a paid EFT membership.")
    event = PaymentWebhookEvent.objects.filter(
        provider=provider, provider_event_id=reference,
        event_type="SUBSCRIPTION_COMPLETE", payload__mandate_id=str(mandate_id),
    ).first()
    if event is None:
        mode = "sandbox" if mandate.sandbox else "live"
        event, _ = PaymentWebhookEvent.objects.get_or_create(
            provider=provider, provider_event_id=f"subscription:{mode}:{reference}",
            defaults={"event_type": "SUBSCRIPTION_COMPLETE", "payload": {
                "mandate_id": str(mandate_id), "amount": str(gross),
            }},
        )
    if event.payload.get("mandate_id") != str(mandate_id):
        raise ValueError("Payment reference already assigned.")
    subscription = mandate.subscription
    if subscription and subscription.provider_subscription_reference != token:
        raise ValueError("Unexpected subscription token.")
    if event.processed:
        return
    if mandate.cancelled_at or (subscription and not subscription.is_current):
        raise ValueError("Charge requires reconciliation.")
    now = timezone.now()
    if subscription:
        period_start = subscription.current_period_end
        if now < period_start - timedelta(days=1):
            raise ValueError("Early renewal requires reconciliation.")
        next_date = next_month(period_start.astimezone(SA).date(), mandate.first_renewal.day)
    else:
        subscription = change_subscription(
            vendor=mandate.vendor, new_plan=mandate.plan, billing_interval=VendorSubscription.BillingInterval.MONTHLY,
            replace_current=True,
        )
        period_start = now
        next_date = mandate.first_renewal
        if next_date <= now.astimezone(SA).date():
            raise ValueError("Late initial charge requires reconciliation.")
        subscription.provider_subscription_reference = token
        mandate.subscription = subscription
        mandate.save(update_fields=["subscription"])
    subscription.current_period_start = period_start
    subscription.current_period_end = datetime.combine(next_date, time.min, SA)
    if provider == "EFT":
        subscription.current_period_end = datetime.combine(next_date, now.astimezone(SA).time(), SA)
    subscription.save(update_fields=["provider_subscription_reference", "current_period_start", "current_period_end", "updated_at"])
    SubscriptionEvent.objects.create(
        subscription=subscription, actor=mandate.eft_reviewed_by, event_type=SubscriptionEvent.EventType.ACTIVATED,
        metadata={f"{provider.lower()}_payment_reference": reference, "amount": str(gross)},
    )
    event.processed = True
    event.save(update_fields=["processed"])
