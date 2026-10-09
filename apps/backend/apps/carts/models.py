import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.offerings.models import Offering


class Cart(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CONVERTED = "CONVERTED", "Converted"
        ABANDONED = "ABANDONED", "Abandoned"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="carts",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "carts_cart"

        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status="ACTIVE"),
                name="unique_active_cart_per_user",
            ),
        ]

    def __str__(self):
        return f"{self.user} - {self.status}"


class CartItem(models.Model):
    class ItemType(models.TextChoices):
        PHYSICAL_PRODUCT = (
            "PHYSICAL_PRODUCT",
            "Physical Product",
        )

        SERVICE = (
            "SERVICE",
            "Service",
        )

        BOOKING = (
            "BOOKING",
            "Booking",
        )

        RENTAL = (
            "RENTAL",
            "Rental",
        )

        DIGITAL_PRODUCT = (
            "DIGITAL_PRODUCT",
            "Digital Product",
        )

        QUOTE = (
            "QUOTE",
            "Accepted Quote",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items",
    )

    item_type = models.CharField(
        max_length=30,
        choices=ItemType.choices,
    )

    offering = models.ForeignKey(
        Offering,
        on_delete=models.PROTECT,
        related_name="cart_items",
    )

    product_variant = models.ForeignKey(
        "products.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cart_items",
    )

    inventory_level = models.ForeignKey(
        "inventory.InventoryLevel",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cart_items",
    )

    service_package = models.ForeignKey(
        "service_offerings.ServicePackage",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cart_items",
    )

    booking_hold = models.ForeignKey(
        "bookings.BookingHold",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cart_items",
    )

    rental_hold = models.ForeignKey(
        "rentals.RentalHold",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cart_items",
    )

    quote = models.ForeignKey(
        "quotes.Quote",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cart_items",
    )

    quantity = models.PositiveIntegerField(
        default=1,
    )

    unit_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "carts_item"

    @property
    def subtotal(self):
        return (
            self.unit_price
            * self.quantity
        )

    def __str__(self):
        return (
            f"{self.offering.title} "
            f"x {self.quantity}"
        )