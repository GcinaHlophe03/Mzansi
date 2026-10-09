import uuid
from decimal import Decimal

from django.db import models


class ShippingMethod(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    store = models.ForeignKey(
        "stores.Store",
        on_delete=models.CASCADE,
        related_name="shipping_methods",
    )

    name = models.CharField(
        max_length=150,
    )

    code = models.CharField(
        max_length=100,
    )

    provider = models.CharField(
        max_length=100,
        default="MANUAL",
    )

    service_code = models.CharField(
        max_length=100,
        blank=True,
    )

    flat_rate = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    free_shipping_threshold = (
        models.DecimalField(
            max_digits=14,
            decimal_places=2,
            null=True,
            blank=True,
        )
    )

    is_default = models.BooleanField(
        default=False,
    )

    is_active = models.BooleanField(
        default=True,
    )

    class Meta:
        db_table = "shipping_method"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "store",
                    "code",
                ],
                name="unique_store_shipping_code",
            ),
        ]


class CartShippingSelection(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    cart = models.ForeignKey(
        "carts.Cart",
        on_delete=models.CASCADE,
        related_name="shipping_selections",
    )

    store = models.ForeignKey(
        "stores.Store",
        on_delete=models.CASCADE,
    )

    shipping_method = models.ForeignKey(
        ShippingMethod,
        on_delete=models.PROTECT,
    )

    class Meta:
        db_table = "shipping_cart_selection"

        constraints = [
            models.UniqueConstraint(
                fields=["cart", "store"],
                name="unique_cart_store_shipping",
            ),
        ]


class Shipment(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        READY = "READY", "Ready"
        SHIPPED = "SHIPPED", "Shipped"
        IN_TRANSIT = (
            "IN_TRANSIT",
            "In Transit",
        )
        DELIVERED = "DELIVERED", "Delivered"
        FAILED = "FAILED", "Failed"
        RETURNED = "RETURNED", "Returned"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    seller_order = models.ForeignKey(
        "orders.SellerOrder",
        on_delete=models.PROTECT,
        related_name="shipments",
    )

    shipping_method = models.ForeignKey(
        ShippingMethod,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    provider = models.CharField(
        max_length=100,
        blank=True,
    )

    provider_reference = models.CharField(
        max_length=255,
        blank=True,
    )

    tracking_number = models.CharField(
        max_length=255,
        blank=True,
    )

    shipping_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
    )

    shipped_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    delivered_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "shipping_shipment"


class ShipmentItem(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name="items",
    )

    order_item = models.ForeignKey(
        "orders.OrderItem",
        on_delete=models.PROTECT,
        related_name="shipment_items",
    )

    quantity = models.PositiveIntegerField()

    class Meta:
        db_table = "shipping_shipment_item"


class TrackingEvent(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name="tracking_events",
    )

    status = models.CharField(
        max_length=100,
    )

    description = models.TextField(
        blank=True,
    )

    location = models.CharField(
        max_length=255,
        blank=True,
    )

    occurred_at = models.DateTimeField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "shipping_tracking_event"

        ordering = [
            "occurred_at",
        ]