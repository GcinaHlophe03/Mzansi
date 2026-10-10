from rest_framework import serializers

from apps.common.files.validators import (
    validate_private_attachment,
)
from apps.moderation.models import (
    DisputeEvidence,
    ReportEvidence,
)


class EvidenceUploadSerializer(
    serializers.Serializer
):
    description = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=5000,
    )

    file = serializers.FileField(
        required=False,
        allow_null=True,
        validators=[
            validate_private_attachment,
        ],
    )

    def validate(self, attrs):
        if (
            not attrs.get("file")
            and not (
                attrs.get(
                    "description",
                    "",
                )
                .strip()
            )
        ):
            raise serializers.ValidationError(
                (
                    "Provide a file or "
                    "a description."
                )
            )

        return attrs


class DisputeEvidenceSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = DisputeEvidence

        fields = [
            "id",
            "description",
            "original_filename",
            "mime_type",
            "file_size_bytes",
            "visibility",
            "created_at",
        ]

        read_only_fields = fields


class ReportEvidenceSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = ReportEvidence

        fields = [
            "id",
            "description",
            "original_filename",
            "mime_type",
            "file_size_bytes",
            "created_at",
        ]

        read_only_fields = fields


class EvidenceDownloadSerializer(
    serializers.Serializer
):
    url = serializers.URLField(
        read_only=True,
    )

    expires_in = serializers.IntegerField(
        read_only=True,
    )