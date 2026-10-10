from rest_framework import serializers

from apps.carts.models import (
    Cart,
    CartItem,
)


class CartItemSerializer(
    serializers.ModelSerializer
):
    offering_title = (
        serializers.CharField(
            source="offering.title",
            read_only=True,
        )
    )

    offering_type = (
        serializers.CharField(
            source="offering.offering_type",
            read_only=True,
        )
    )

    store_id = serializers.UUIDField(
        source="offering.store_id",
        read_only=True,
    )

    store_name = serializers.CharField(
        source="offering.store.name",
        read_only=True,
    )

    subtotal = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = CartItem

        fields = [
            "id",
            "item_type",
            "offering",
            "offering_title",
            "offering_type",
            "store_id",
            "store_name",
            "product_variant",
            "service_package",
            "booking_hold",
            "rental_hold",
            "quote",
            "quantity",
            "unit_price",
            "subtotal",
            "currency",
            "metadata",
        ]


class CartSerializer(
    serializers.ModelSerializer
):
    items = CartItemSerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = Cart

        fields = [
            "id",
            "status",
            "currency",
            "items",
            "created_at",
            "updated_at",
        ]


class AddProductSerializer(
    serializers.Serializer
):
    variant_id = serializers.UUIDField()

    quantity = serializers.IntegerField(
        min_value=1,
        default=1,
    )


class AddServiceSerializer(
    serializers.Serializer
):
    service_id = serializers.UUIDField()

    package_id = serializers.UUIDField(
        required=False,
        allow_null=True,
    )


class HoldSerializer(
    serializers.Serializer
):
    hold_id = serializers.UUIDField()


class DigitalProductCartSerializer(
    serializers.Serializer
):
    digital_product_id = (
        serializers.UUIDField()
    )


class QuoteCartSerializer(
    serializers.Serializer
):
    quote_id = serializers.UUIDField()


class UpdateCartItemSerializer(
    serializers.Serializer
):
    quantity = serializers.IntegerField(
        min_value=1,
    )


class ShippingSelectionSerializer(
    serializers.Serializer
):
    store_id = serializers.UUIDField()

    shipping_method_id = (
        serializers.UUIDField()
    )