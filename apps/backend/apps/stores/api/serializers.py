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

    class Meta:
        model = Store

        fields = [
            "id",
            "name",
            "slug",
            "short_description",
            "description",
            "logo",
            "banner",
            "vendor_name",
            "support_email",
            "support_phone",
        ]