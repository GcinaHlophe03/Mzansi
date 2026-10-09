import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.products.models import ProductVariant
from apps.stores.models import Store
from apps.vendors.models import Vendor


class InventoryLocation(models.Model):
    class LocationType(models.TextChoices):
        WAREHOUSE = "WAREHOUSE", "Warehouse"
        STORE = "STORE", "Store"
        THIRD_PARTY = "THIRD_PARTY", "Third Party"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="inventory_locations",
    )

    store = models.ForeignKey(
        Store,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inventory_locations",
    )

    code = models.CharField(
        max_length=50,
    )

    name = models.CharField(
        max_length=150,
    )

    location_type = models.CharField(
        max_length=30,
        choices=LocationType.choices,
        default=LocationType.WAREHOUSE,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "inventory_location"

        constraints = [
            models.UniqueConstraint(
                fields=["vendor", "code"],
                name="unique_vendor_inventory_location_code",
            ),
        ]

    def __str__(self):
        return f"{self.vendor} - {self.name}"


class InventoryLevel(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="inventory_levels",
    )

    location = models.ForeignKey(
        InventoryLocation,
        on_delete=models.CASCADE,
        related_name="inventory_levels",
    )

    quantity_on_hand = models.PositiveIntegerField(
        default=0,
    )

    quantity_reserved = models.PositiveIntegerField(
        default=0,
    )

    reorder_point = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "inventory_level"

        constraints = [
            models.UniqueConstraint(
                fields=["variant", "location"],
                name="unique_variant_inventory_location",
            ),

            models.CheckConstraint(
                condition=Q(
                    quantity_reserved__lte=F(
                        "quantity_on_hand"
                    )
                ),
                name="inventory_reserved_lte_on_hand",
            ),
        ]

    @property
    def available_quantity(self):
        return (
            self.quantity_on_hand
            - self.quantity_reserved
        )

    @property
    def is_low_stock(self):
        return (
            self.available_quantity
            <= self.reorder_point
        )

    def __str__(self):
        return (
            f"{self.variant} @ "
            f"{self.location.name}"
        )


class StockMovement(models.Model):
    class MovementType(models.TextChoices):
        STOCK_IN = "STOCK_IN", "Stock In"
        SALE = "SALE", "Sale"
        RETURN = "RETURN", "Return"
        DAMAGE = "DAMAGE", "Damage"
        CORRECTION = "CORRECTION", "Correction"
        TRANSFER_IN = "TRANSFER_IN", "Transfer In"
        TRANSFER_OUT = "TRANSFER_OUT", "Transfer Out"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    inventory_level = models.ForeignKey(
        InventoryLevel,
        on_delete=models.CASCADE,
        related_name="movements",
    )

    movement_type = models.CharField(
        max_length=30,
        choices=MovementType.choices,
    )

    quantity_delta = models.IntegerField()

    balance_after = models.PositiveIntegerField()

    reference_type = models.CharField(
        max_length=100,
        blank=True,
    )

    reference_id = models.CharField(
        max_length=255,
        blank=True,
    )

    note = models.TextField(
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "inventory_stock_movement"

        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=~Q(
                    quantity_delta=0
                ),
                name="stock_movement_non_zero",
            ),
        ]


class StockReservation(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CONSUMED = "CONSUMED", "Consumed"
        RELEASED = "RELEASED", "Released"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    inventory_level = models.ForeignKey(
        InventoryLevel,
        on_delete=models.CASCADE,
        related_name="reservations",
    )

    quantity = models.PositiveIntegerField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    reference_type = models.CharField(
        max_length=100,
        blank=True,
    )

    reference_id = models.CharField(
        max_length=255,
        blank=True,
    )

    expires_at = models.DateTimeField()

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_reservations",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "inventory_stock_reservation"

        indexes = [
            models.Index(
                fields=[
                    "status",
                    "expires_at",
                ],
                name="stock_reserve_expiry_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="stock_reservation_positive",
            ),
        ]

    @property
    def has_expired(self):
        return (
            self.status == self.Status.ACTIVE
            and self.expires_at <= timezone.now()
        )