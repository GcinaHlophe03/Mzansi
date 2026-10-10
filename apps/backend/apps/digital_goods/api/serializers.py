from rest_framework import serializers

from apps.common.files.validators import (
    validate_private_attachment,
)
from apps.digital_goods.models import (
    DigitalAsset,
    DigitalEntitlement,
)


class DigitalAssetSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = DigitalAsset

        fields = [
            "id",
            "name",
            "original_filename",
            "mime_type",
            "file_size_bytes",
            "sort_order",
            "is_active",
        ]

        read_only_fields = fields


class DigitalAssetUploadSerializer(
    serializers.Serializer
):
    name = serializers.CharField(
        max_length=255,
    )

    file = serializers.FileField(
        validators=[
            validate_private_attachment,
        ],
    )

    sort_order = (
        serializers.IntegerField(
            min_value=0,
            required=False,
            default=0,
        )
    )


class DigitalEntitlementSerializer(
    serializers.ModelSerializer
):
    offering_id = (
        serializers.UUIDField(
            source=(
                "digital_product"
                ".offering_id"
            ),
            read_only=True,
        )
    )

    title = serializers.CharField(
        source=(
            "digital_product"
            ".offering.title"
        ),
        read_only=True,
    )

    delivery_type = (
        serializers.CharField(
            source=(
                "digital_product"
                ".delivery_type"
            ),
            read_only=True,
        )
    )

    class Meta:
        model = DigitalEntitlement

        fields = [
            "id",
            "offering_id",
            "title",
            "delivery_type",
            "status",
            "granted_at",
            "expires_at",
            "max_downloads",
            "downloads_used",
        ]

        read_only_fields = fields


class DigitalDownloadSerializer(
    serializers.Serializer
):
    url = serializers.URLField()
    expires_in = serializers.IntegerField()
    download_event_id = (
        serializers.UUIDField()
    )
    downloads_used = (
        serializers.IntegerField()
    )
    downloads_remaining = (
        serializers.IntegerField(
            allow_null=True,
        )
    )