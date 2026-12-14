from drf_spectacular.utils import (
    extend_schema_field,
)

from rest_framework import serializers

from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from apps.common.files.validators import (
    validate_public_image,
    validate_public_media_kind,
)

from apps.analytics.models import (
    VendorDailyMetric,
)
from apps.inventory.models import (
    InventoryLevel,
)
from apps.offerings.models import (
    Offering,
    OfferingMedia,
)
from apps.orders.models import (
    SellerOrder,
)
from apps.stores.models import (
    Store,
)
from apps.vendors.models import (
    Vendor,
    VendorMembership,
)


class SellerVendorSerializer(
    serializers.ModelSerializer
):
    my_role = (
        serializers.SerializerMethodField()
    )

    @extend_schema_field(
        serializers.CharField(
            allow_null=True
        )
    )
    def get_my_role(
        self,
        obj,
    ):
        request = self.context.get(
            "request"
        )

        if (
            request is None
            or not request.user
            .is_authenticated
        ):
            return None

        membership = (
            VendorMembership.objects
            .filter(
                vendor=obj,
                user=request.user,
                status=(
                    VendorMembership
                    .Status
                    .ACTIVE
                ),
            )
            .first()
        )

        if not membership:
            return None

        return membership.role

    class Meta:
        model = Vendor

        fields = [
            "id",
            "legal_name",
            "trading_name",
            "business_type",
            "status",
            "verification_status",
            "support_email",
            "support_phone",
            "my_role",
            "created_at",
        ]


class StoreImageUploadSerializer(
    serializers.Serializer
):
    file = serializers.ImageField()

    def validate_file(self, file):
        try:
            validate_public_image(file)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return file


class SellerOfferingMediaSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = OfferingMedia

        fields = [
            "id",
            "media_type",
            "file",
            "alt_text",
            "sort_order",
            "is_primary",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "media_type",
            "file",
            "alt_text",
            "sort_order",
            "is_primary",
            "created_at",
        ]


class OfferingMediaUploadSerializer(
    serializers.Serializer
):
    file = serializers.FileField()

    media_type = serializers.ChoiceField(
        choices=(
            OfferingMedia
            .MediaType
            .choices
        ),
        default=(
            OfferingMedia
            .MediaType
            .IMAGE
        ),
    )

    alt_text = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=255,
        default="",
    )

    sort_order = serializers.IntegerField(
        required=False,
        min_value=0,
        default=0,
    )

    is_primary = serializers.BooleanField(
        required=False,
        default=False,
    )

    def validate(
        self,
        attrs,
    ):
        file = attrs["file"]

        media_type = attrs[
            "media_type"
        ]

        try:
            validate_public_media_kind(
                file=file,
                media_type=media_type,
            )

        except DjangoValidationError as exc:
            if hasattr(
                exc,
                "messages",
            ):
                message = " ".join(
                    exc.messages
                )
            else:
                message = str(exc)

            raise serializers.ValidationError(
                {
                    "media_type": message,
                }
            ) from exc

        return attrs

    
class OfferingMediaOrderItemSerializer(
    serializers.Serializer
):
    id = serializers.UUIDField()

    sort_order = serializers.IntegerField(
        min_value=0,
    )


class OfferingMediaReorderSerializer(
    serializers.Serializer
):
    items = (
        OfferingMediaOrderItemSerializer(
            many=True
        )
    )

    def validate_items(
        self,
        value,
    ):
        ids = [
            str(item["id"])
            for item in value
        ]

        if len(ids) != len(set(ids)):
            raise serializers.ValidationError(
                (
                    "Duplicate media IDs "
                    "are not allowed."
                )
            )

        return value


class SellerStoreSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = Store

        fields = [
            "id",
            "vendor",
            "name",
            "slug",
            "short_description",
            "description",
            "logo",
            "banner",
            "status",
            "is_primary",
            "support_email",
            "support_phone",
            "published_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "vendor",
            "name",
            "slug",
            "short_description",
            "description",
            "logo",
            "banner",
            "status",
            "is_primary",
            "support_email",
            "support_phone",
            "published_at",
            "created_at",
            "updated_at",
        ]


class SellerOfferingSerializer(
    serializers.ModelSerializer
):
    store_name = serializers.CharField(
        source="store.name",
        read_only=True,
    )

    media = SellerOfferingMediaSerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = Offering

        fields = [
            "id",
            "store",
            "store_name",
            "category",
            "offering_type",
            "pricing_type",
            "status",
            "moderation_status",
            "title",
            "slug",
            "short_description",
            "description",
            "base_price",
            "currency",
            "media",
            "published_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "store",
            "store_name",
            "category",
            "offering_type",
            "pricing_type",
            "status",
            "moderation_status",
            "title",
            "slug",
            "short_description",
            "description",
            "base_price",
            "currency",
            "media",
            "published_at",
            "created_at",
            "updated_at",
        ]


class SellerInventorySerializer(
    serializers.ModelSerializer
):
    variant_sku = serializers.CharField(
        source="variant.seller_sku",
        read_only=True,
    )

    offering_title = (
        serializers.CharField(
            source=(
                "variant.product."
                "offering.title"
            ),
            read_only=True,
        )
    )

    location_name = (
        serializers.CharField(
            source="location.name",
            read_only=True,
        )
    )

    available_quantity = (
        serializers.IntegerField(
            read_only=True,
        )
    )

    class Meta:
        model = InventoryLevel

        fields = [
            "id",
            "variant",
            "variant_sku",
            "offering_title",
            "location",
            "location_name",
            "quantity_on_hand",
            "quantity_reserved",
            "available_quantity",
            "reorder_point",
            "updated_at",
        ]


class InventoryAdjustmentSerializer(
    serializers.Serializer
):
    quantity_delta = (
        serializers.IntegerField()
    )

    note = serializers.CharField(
        required=False,
        allow_blank=True,
    )

    def validate_quantity_delta(
        self,
        value,
    ):
        if value == 0:
            raise serializers.ValidationError(
                (
                    "Adjustment cannot "
                    "be zero."
                )
            )

        return value


class SellerPortalOrderSerializer(
    serializers.ModelSerializer
):
    order_number = serializers.CharField(
        source="order.order_number",
        read_only=True,
    )

    customer_id = serializers.UUIDField(
        source="order.customer_id",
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
            "order",
            "order_number",
            "customer_id",
            "vendor",
            "store",
            "store_name",
            "items_subtotal",
            "discount_amount",
            "shipping_amount",
            "tax_amount",
            "commission_rate",
            "commission_amount",
            "vendor_net_amount",
            "total_amount",
            "status",
            "created_at",
        ]


class VendorDailyMetricSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = VendorDailyMetric

        fields = [
            "date",
            "offering_views",
            "store_views",
            "saves",
            "add_to_carts",
            "orders",
            "units_sold",
            "gross_revenue",
            "discounts",
            "commission",
            "vendor_net_revenue",
        ]