from django.conf import settings
from django.utils import timezone

from drf_spectacular.utils import (
    extend_schema_field,
)

from rest_framework import serializers

from apps.checkout.models import CheckoutSession
from apps.payments.models import Payment
from apps.payments.services.payment_service import get_gateway


class StartCheckoutSerializer(
    serializers.Serializer
):
    idempotency_key = (
        serializers.CharField(
            max_length=255,
        )
    )

    shipping_address = (
        serializers.JSONField()
    )

    billing_address = (
        serializers.JSONField()
    )

    coupon_code = (
        serializers.CharField(
            required=False,
            allow_blank=True,
            max_length=100,
        )
    )

    payment_provider = (
        serializers.ChoiceField(
            choices=[
                "FAKE",
                "PAYFAST",
                "PAYSTACK",
            ],
            default=lambda: "PAYSTACK" if settings.PAYSTACK_SECRET_KEY else "FAKE" if settings.ALLOW_FAKE_PAYMENTS else "PAYFAST",
        )
    )


class HostedPaymentFormSerializer(serializers.Serializer):
    url = serializers.URLField()
    method = serializers.ChoiceField(choices=["POST"])
    fields = serializers.DictField(child=serializers.CharField())


class CheckoutPaymentSerializer(
    serializers.Serializer
):
    id = serializers.UUIDField()

    provider = serializers.CharField()

    status = serializers.CharField()

    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    currency = serializers.CharField()

    checkout_form = HostedPaymentFormSerializer(allow_null=True, required=False)

    checkout_url = serializers.CharField(
        allow_null=True,
        allow_blank=True,
        required=False,
    )


class CheckoutSessionSerializer(
    serializers.ModelSerializer
):
    order_id = serializers.UUIDField(
        source="order.id",
        read_only=True,
        allow_null=True,
    )

    order_number = (
        serializers.CharField(
            source="order.order_number",
            read_only=True,
            allow_null=True,
        )
    )

    payment = (
        serializers.SerializerMethodField()
    )

    @extend_schema_field(
        CheckoutPaymentSerializer(
            allow_null=True
        )
    )
    def get_payment(
        self,
        obj,
    ):
        if not obj.order_id:
            return None

        payment = (
            obj.order
            .payments
            .order_by(
                "-created_at"
            )
            .first()
        )

        if not payment:
            return None

        checkout_form = None
        if (
            payment.provider == "PAYFAST"
            and payment.status == Payment.Status.PENDING
            and obj.expires_at > timezone.now()
        ):
            try:
                gateway = get_gateway(payment.provider)
            except ValueError:
                pass
            else:
                checkout_form = gateway.checkout_form(payment)

        return {
            "id": payment.id,
            "checkout_form": checkout_form,
            "provider": (
                payment.provider
            ),
            "status": payment.status,
            "amount": payment.amount,
            "currency": (
                payment.currency
            ),
            "checkout_url": (
                payment.checkout_url
            ),
        }

    class Meta:
        model = CheckoutSession

        fields = [
            "id",
            "status",
            "order_id",
            "order_number",
            "pricing_snapshot",
            "payment",
            "expires_at",
            "created_at",
        ]