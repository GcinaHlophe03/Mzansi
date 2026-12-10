from django.utils.text import slugify
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.stores.models import Store


class PublicStoreSerializer(
    serializers.ModelSerializer
):
    vendor_name = (
        serializers.CharField(
            source=(
                "vendor.trading_name"
            ),
            read_only=True,
        )
    )

    category = serializers.SlugField(source="category.slug", read_only=True, allow_null=True)

    directory_path = serializers.SerializerMethodField()
    has_promotions = serializers.BooleanField(read_only=True, default=False)

    @extend_schema_field(str)
    def get_directory_path(self, store):
        fields = [slugify(store.province) or "south-africa", slugify(store.city) or "all-cities"]
        if store.category_id:
            category = store.category
            if category.parent_id:
                fields.extend([category.parent.slug, category.slug.removeprefix(category.parent.slug + "-")])
            else:
                fields.append(category.slug)
        else:
            fields.append("businesses")
        return "/" + "/".join(fields + [store.slug]) + "/"

    class Meta:
        model = Store

        fields = [
            "id",
            "name",
            "slug",
            "category",
            "directory_path",
            "has_promotions",
            "directory_type",
            "short_description",
            "description",
            "logo",
            "banner",
            "vendor_name",
            "street_address",
            "city",
            "province",
            "website_url",
            "support_email",
            "support_phone",
            "whatsapp_number",
        ]