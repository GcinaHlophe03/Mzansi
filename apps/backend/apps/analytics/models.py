import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models


class AnalyticsEvent(models.Model):
    class EventType(models.TextChoices):
        OFFERING_VIEW = (
            "OFFERING_VIEW",
            "Offering View",
        )
        STORE_VIEW = (
            "STORE_VIEW",
            "Store View",
        )
        DIRECTORY_CONTACT = "DIRECTORY_CONTACT", "Directory contact click"
        DIRECTORY_FAVORITE = "DIRECTORY_FAVORITE", "Directory favorite saved"
        SEARCH = "SEARCH", "Search"
        SAVE_OFFERING = (
            "SAVE_OFFERING",
            "Save Offering",
        )
        ADD_TO_CART = (
            "ADD_TO_CART",
            "Add To Cart",
        )
        CHECKOUT_STARTED = (
            "CHECKOUT_STARTED",
            "Checkout Started",
        )
        PURCHASE = (
            "PURCHASE",
            "Purchase",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    event_type = models.CharField(
        max_length=40,
        choices=EventType.choices,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analytics_events",
    )

    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analytics_events",
    )

    store = models.ForeignKey(
        "stores.Store",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analytics_events",
    )

    offering = models.ForeignKey(
        "offerings.Offering",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analytics_events",
    )

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analytics_events",
    )

    session_id = models.CharField(
        max_length=255,
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    occurred_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "analytics_event"

        indexes = [
            models.Index(
                fields=[
                    "event_type",
                    "occurred_at",
                ],
                name="analytics_event_type_idx",
            ),
            models.Index(
                fields=[
                    "vendor",
                    "occurred_at",
                ],
                name="analytics_vendor_date_idx",
            ),
        ]


class VendorDailyMetric(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.CASCADE,
        related_name="daily_metrics",
    )

    date = models.DateField()

    offering_views = (
        models.PositiveBigIntegerField(
            default=0,
        )
    )

    store_views = models.PositiveBigIntegerField(
        default=0,
    )

    saves = models.PositiveBigIntegerField(
        default=0,
    )

    add_to_carts = models.PositiveBigIntegerField(
        default=0,
    )

    orders = models.PositiveBigIntegerField(
        default=0,
    )

    units_sold = models.PositiveBigIntegerField(
        default=0,
    )

    gross_revenue = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    discounts = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    commission = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    vendor_net_revenue = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "analytics_vendor_daily"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "vendor",
                    "date",
                ],
                name="unique_vendor_daily_metric",
            ),
        ]


class PlatformDailyMetric(models.Model):
    date = models.DateField(
        primary_key=True,
    )

    gross_merchandise_value = (
        models.DecimalField(
            max_digits=20,
            decimal_places=2,
            default=Decimal("0.00"),
        )
    )

    marketplace_commission = (
        models.DecimalField(
            max_digits=20,
            decimal_places=2,
            default=Decimal("0.00"),
        )
    )

    orders = models.PositiveBigIntegerField(
        default=0,
    )

    seller_orders = (
        models.PositiveBigIntegerField(
            default=0,
        )
    )

    units_sold = models.PositiveBigIntegerField(
        default=0,
    )

    active_vendors = (
        models.PositiveBigIntegerField(
            default=0,
        )
    )

    new_customers = (
        models.PositiveBigIntegerField(
            default=0,
        )
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "analytics_platform_daily"