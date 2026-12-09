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

    class Meta:
        model = Store

        fields = [
            "id",
            "name",
            "slug",
            "category",
            "short_description",
            "description",
            "logo",
            "banner",
            "vendor_name",
            "city",
            "province",
            "website_url",
            "support_email",
            "support_phone",
        ]