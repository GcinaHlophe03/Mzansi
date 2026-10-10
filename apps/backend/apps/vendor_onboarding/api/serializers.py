from rest_framework import (
    serializers,
)

from apps.vendor_onboarding.models import (
    VendorOnboardingApplication,
    VendorVerificationDocument,
)


class SellerVerificationDocumentSerializer(
    serializers.ModelSerializer
):
    document_type_display = (
        serializers.CharField(
            source=(
                "get_document_type_display"
            ),
            read_only=True,
        )
    )

    class Meta:
        model = (
            VendorVerificationDocument
        )

        fields = [
            "id",
            "application",
            "document_type",
            "document_type_display",
            "original_filename",
            "mime_type",
            "file_size_bytes",
            "status",
            "is_current",
            "expiry_date",
            "reviewed_at",
            "review_note",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields


class VerificationDocumentUploadSerializer(
    serializers.Serializer
):
    document_type = (
        serializers.ChoiceField(
            choices=(
                VendorVerificationDocument
                .DocumentType
                .choices
            )
        )
    )

    file = serializers.FileField()

    expiry_date = serializers.DateField(
        required=False,
        allow_null=True,
    )


class VerificationDocumentDownloadSerializer(
    serializers.Serializer
):
    url = serializers.URLField(
        read_only=True
    )

    expires_in = serializers.IntegerField(
        read_only=True
    )


class SellerOnboardingApplicationSerializer(
    serializers.ModelSerializer
):
    vendor_name = serializers.CharField(
        source="vendor.trading_name",
        read_only=True,
    )

    class Meta:
        model = (
            VendorOnboardingApplication
        )

        fields = [
            "id",
            "vendor",
            "vendor_name",
            "status",
            "is_current",
            "business_description",
            "website_url",
            "industry",
            "submitted_at",
            "review_started_at",
            "completed_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields