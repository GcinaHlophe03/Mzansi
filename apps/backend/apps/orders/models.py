import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class PaymentStatus(models.TextChoices):
        UNPAID = "UNPAID", "Unpaid"
        PENDING = "PENDING", "Pending"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"
        PARTIALLY_REFUNDED = (
            "PARTIALLY_REFUNDED",
            "Partially Refunded",
        )
        REFUNDED = "REFUNDED", "Refunded"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    order_number = models.CharField(
        max_length=50,
        unique=True,
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    subtotal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    discount_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    shipping_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    tax_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
    )

    payment_status = models.CharField(
        max_length=30,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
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

    placed_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "orders_order"
        ordering = ["-placed_at"]


class SellerOrder(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        PROCESSING = "PROCESSING", "Processing"
        SHIPPED = "SHIPPED", "Shipped"
        DELIVERED = "DELIVERED", "Delivered"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="seller_orders",
    )

    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        related_name="seller_orders",
    )

    store = models.ForeignKey(
        "stores.Store",
        on_delete=models.PROTECT,
        related_name="seller_orders",
    )

    items_subtotal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    discount_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    shipping_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    tax_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    commission_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    vendor_net_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "orders_seller_order"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "order",
                    "store",
                ],
                name="unique_order_store",
            ),
        ]


class OrderItem(models.Model):
    class ItemType(models.TextChoices):
        PHYSICAL_PRODUCT = (
            "PHYSICAL_PRODUCT",
            "Physical Product",
        )
        SERVICE = "SERVICE", "Service"
        BOOKING = "BOOKING", "Booking"
        RENTAL = "RENTAL", "Rental"
        DIGITAL_PRODUCT = (
            "DIGITAL_PRODUCT",
            "Digital Product",
        )
        QUOTE = "QUOTE", "Quote"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    seller_order = models.ForeignKey(
        SellerOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )

    offering = models.ForeignKey(
        "offerings.Offering",
        on_delete=models.PROTECT,
        related_name="order_items",
    )

    item_type = models.CharField(
        max_length=30,
        choices=ItemType.choices,
    )

    title_snapshot = models.CharField(
        max_length=255,
    )

    sku_snapshot = models.CharField(
        max_length=100,
        blank=True,
    )

    unit_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    quantity = models.PositiveIntegerField(
        default=1,
    )

    subtotal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    discount_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    tax_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    product_variant = models.ForeignKey(
        "products.ProductVariant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="order_items",
    )

    stock_reservation = models.ForeignKey(
        "inventory.StockReservation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
    )

    service_package = models.ForeignKey(
        "service_offerings.ServicePackage",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    booking_hold = models.ForeignKey(
        "bookings.BookingHold",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    rental_hold = models.ForeignKey(
        "rentals.RentalHold",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    rental_reservation = (
        models.ForeignKey(
            "rentals.RentalReservation",
            on_delete=models.SET_NULL,
            null=True,
            blank=True,
        )
    )

    quote = models.ForeignKey(
        "quotes.Quote",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    digital_entitlement = models.ForeignKey(
        "digital_goods.DigitalEntitlement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    metadata_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    class Meta:
        db_table = "orders_item"