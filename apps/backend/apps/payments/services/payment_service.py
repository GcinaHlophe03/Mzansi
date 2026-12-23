import logging

from django.conf import settings
from django.db import transaction

from apps.orders.models import Order
from apps.orders.services.order_service import (
    finalize_paid_order,
)
from apps.payments.models import (
    Payment,
    PaymentAttempt,
)
from apps.payments.providers.fake import (
    FakePaymentGateway,
)

from apps.payments.providers.paystack import PaystackGateway, available
from apps.payments.providers.payfast import PayfastGateway


logger = logging.getLogger(__name__)


def missing_payfast_settings():
    checks = {
        "PAYFAST_MERCHANT_ID": bool(settings.PAYFAST_MERCHANT_ID),
        "PAYFAST_MERCHANT_KEY": bool(settings.PAYFAST_MERCHANT_KEY),
        "PAYFAST_PASSPHRASE": bool(settings.PAYFAST_PASSPHRASE),
        "PUBLIC_API_URL": settings.PUBLIC_API_URL.startswith("https://"),
        "WEB_URL": settings.WEB_URL.startswith("https://"),
    }
    return [name for name, configured in checks.items() if not configured]


def get_gateway(provider):
    if provider == "PAYSTACK" and available():
        return PaystackGateway()
    if provider == "FAKE" and settings.ALLOW_FAKE_PAYMENTS:
        return FakePaymentGateway()
    if provider == "PAYFAST" and settings.PAYFAST_ENABLED:
        missing = missing_payfast_settings()
        if not missing:
            return PayfastGateway()
        logger.warning("Payfast configuration incomplete. Check: %s", ", ".join(missing))

    raise ValueError(f"Payment provider unavailable: {provider}")


@transaction.atomic
def create_payment(
    *,
    order,
    provider="FAKE",
    return_url="",
    cancel_url="",
):
    payment = Payment.objects.create(
        order=order,
        provider=provider,
        amount=order.total_amount,
        currency=order.currency,
    )

    attempt = (
        PaymentAttempt.objects.create(
            payment=payment,
            attempt_number=1,
            status="CREATED",
        )
    )

    gateway = get_gateway(
        provider
    )

    result = gateway.create_checkout(
        payment=payment,
        return_url=return_url,
        cancel_url=cancel_url,
    )

    payment.provider_reference = (
        result["provider_reference"]
    )

    payment.checkout_url = (
        result["checkout_url"]
    )

    payment.status = (
        Payment.Status.PENDING
    )

    payment.save()

    attempt.provider_reference = (
        payment.provider_reference
    )

    attempt.status = "PENDING"

    attempt.save()

    order.payment_status = (
        Order.PaymentStatus.PENDING
    )

    order.save(
        update_fields=[
            "payment_status",
            "updated_at",
        ]
    )

    return payment


@transaction.atomic
def mark_payment_paid(
    *,
    payment,
    provider_reference="",
):
    payment = (
        Payment.objects
        .select_for_update()
        .select_related("order")
        .get(pk=payment.pk)
    )

    if payment.status == (
        Payment.Status.PAID
    ):
        return payment

    payment.status = (
        Payment.Status.PAID
    )

    if provider_reference:
        payment.provider_reference = (
            provider_reference
        )

    payment.save()

    order = finalize_paid_order(
        order=payment.order
    )

   

    # Imported here deliberately to avoid
    # module-level circular imports.
    from apps.finance.services.ledger_service import (
        record_order_payment,
    )

    record_order_payment(
        order=order
    )

    return payment