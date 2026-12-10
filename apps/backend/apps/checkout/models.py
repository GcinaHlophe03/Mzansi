import uuid

from django.conf import settings
from django.db import models


class CheckoutSession(models.Model):
    class Status(models.TextChoices):
        STARTED = "STARTED", "Started"
        RESERVING = "RESERVING", "Reserving"
        AWAITING_PAYMENT = (
            "AWAITING_PAYMENT",
            "Awaiting Payment",
        )
        COMPLETED = (
            "COMPLETED",
            "Completed",
        )
        FAILED = "FAILED", "Failed"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    cart = models.ForeignKey(
        "carts.Cart",
        on_delete=models.PROTECT,
        related_name="checkout_sessions",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="checkout_sessions",
    )

    idempotency_key = models.CharField(
        max_length=255,
    )

    payment_provider = models.CharField(max_length=32, default="FAKE")

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.STARTED,
    )

    coupon_code = models.CharField(
        max_length=100,
        blank=True,
    )

    shipping_address_snapshot = (
        models.JSONField(
            default=dict,
            blank=True,
        )
    )

    billing_address_snapshot = (
        models.JSONField(
            default=dict,
            blank=True,
        )
    )

    pricing_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="checkout_session",
    )

    expires_at = models.DateTimeField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "checkout_session"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"],
                name="checkout_session_user_idempotency_key",
            ),
        ]
