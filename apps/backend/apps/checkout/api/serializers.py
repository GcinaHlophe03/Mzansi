from drf_spectacular.utils import (
    extend_schema_field,
)

from rest_framework import serializers

from apps.checkout.models import (
    CheckoutSession,
)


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
            ],
            default="FAKE",
        )
    )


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

        return {
            "id": payment.id,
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