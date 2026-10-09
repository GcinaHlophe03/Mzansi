import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q


class Promotion(models.Model):
    class DiscountType(models.TextChoices):
        PERCENTAGE = (
            "PERCENTAGE",
            "Percentage",
        )

        FIXED_AMOUNT = (
            "FIXED_AMOUNT",
            "Fixed Amount",
        )

        FREE_SHIPPING = (
            "FREE_SHIPPING",
            "Free Shipping",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=150,
    )

    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="promotions",
    )

    discount_type = models.CharField(
        max_length=30,
        choices=DiscountType.choices,
    )

    value = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    minimum_subtotal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    maximum_discount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    stores = models.ManyToManyField(
        "stores.Store",
        blank=True,
        related_name="promotions",
    )

    categories = models.ManyToManyField(
        "catalog.Category",
        blank=True,
        related_name="promotions",
    )

    offerings = models.ManyToManyField(
        "offerings.Offering",
        blank=True,
        related_name="promotions",
    )

    starts_at = models.DateTimeField()

    ends_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    usage_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    per_customer_limit = (
        models.PositiveIntegerField(
            null=True,
            blank=True,
        )
    )

    is_automatic = models.BooleanField(
        default=False,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "promotions_promotion"


class Coupon(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    promotion = models.ForeignKey(
        Promotion,
        on_delete=models.CASCADE,
        related_name="coupons",
    )

    code = models.CharField(
        max_length=100,
        unique=True,
    )

    usage_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    def save(
        self,
        *args,
        **kwargs,
    ):
        self.code = (
            self.code.strip().upper()
        )

        super().save(
            *args,
            **kwargs,
        )

    class Meta:
        db_table = "promotions_coupon"


class PromotionRedemption(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    promotion = models.ForeignKey(
        Promotion,
        on_delete=models.PROTECT,
        related_name="redemptions",
    )

    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="redemptions",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="promotion_redemptions",
    )

    order_reference = models.CharField(
        max_length=100,
    )

    discount_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "promotions_redemption"