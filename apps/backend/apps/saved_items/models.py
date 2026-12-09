import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models


class SavedOffering(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_offerings",
    )

    offering = models.ForeignKey(
        "offerings.Offering",
        on_delete=models.CASCADE,
        related_name="saved_by",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "saved_items_offering"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "user",
                    "offering",
                ],
                name="unique_saved_offering",
            ),
        ]


class SavedStore(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_stores",
    )

    store = models.ForeignKey(
        "stores.Store",
        on_delete=models.CASCADE,
        related_name="saved_by",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "saved_items_store"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "user",
                    "store",
                ],
                name="unique_saved_store",
            ),
        ]


class OfferingAlert(models.Model):
    class AlertType(models.TextChoices):
        PRICE_DROP = (
            "PRICE_DROP",
            "Price Drop",
        )

        BACK_IN_STOCK = (
            "BACK_IN_STOCK",
            "Back In Stock",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="offering_alerts",
    )

    offering = models.ForeignKey(
        "offerings.Offering",
        on_delete=models.CASCADE,
        related_name="alerts",
    )

    product_variant = models.ForeignKey(
        "products.ProductVariant",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="alerts",
    )

    alert_type = models.CharField(
        max_length=30,
        choices=AlertType.choices,
    )

    reference_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    target_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    last_triggered_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "saved_items_alert"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "user",
                    "offering",
                    "product_variant",
                    "alert_type",
                ],
                name="unique_offering_alert",
            ),
        ]

class SavedDirectoryListing(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    listing = models.ForeignKey(
        "stores.DirectoryListing", on_delete=models.CASCADE, related_name="saved_by",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "listing"], name="unique_saved_directory_listing"),
        ]
