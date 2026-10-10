from rest_framework import serializers

from apps.orders.models import (
    Order,
    OrderItem,
    SellerOrder,
)


class OrderItemSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = OrderItem

        fields = [
            "id",
            "item_type",
            "title_snapshot",
            "sku_snapshot",
            "unit_price",
            "quantity",
            "subtotal",
            "discount_amount",
            "tax_amount",
            "total_amount",
        ]


class SellerOrderSerializer(
    serializers.ModelSerializer
):
    items = OrderItemSerializer(
        many=True,
        read_only=True,
    )

    store_name = serializers.CharField(
        source="store.name",
        read_only=True,
    )

    class Meta:
        model = SellerOrder

        fields = [
            "id",
            "store",
            "store_name",
            "status",
            "items_subtotal",
            "discount_amount",
            "shipping_amount",
            "tax_amount",
            "total_amount",
            "items",
        ]


class OrderSerializer(
    serializers.ModelSerializer
):
    seller_orders = (
        SellerOrderSerializer(
            many=True,
            read_only=True,
        )
    )

    class Meta:
        model = Order

        fields = [
            "id",
            "order_number",
            "currency",
            "subtotal",
            "discount_amount",
            "shipping_amount",
            "tax_amount",
            "total_amount",
            "status",
            "payment_status",
            "shipping_address_snapshot",
            "billing_address_snapshot",
            "seller_orders",
            "placed_at",
        ]