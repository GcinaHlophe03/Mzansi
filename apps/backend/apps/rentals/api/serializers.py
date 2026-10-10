from rest_framework import serializers

from apps.common.files.validators import (
    validate_private_image,
)
from apps.rentals.models import (
    RentalConditionEvidence,
)


class RentalEvidenceSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = (
            RentalConditionEvidence
        )

        fields = [
            "id",
            "evidence_type",
            "original_filename",
            "note",
            "uploaded_as",
            "created_at",
        ]

        read_only_fields = fields


class RentalEvidenceUploadSerializer(
    serializers.Serializer
):
    evidence_type = (
        serializers.ChoiceField(
            choices=(
                RentalConditionEvidence
                .EvidenceType
                .choices
            )
        )
    )

    file = serializers.ImageField(
        validators=[
            validate_private_image,
        ]
    )

    note = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
    )


class RentalEvidenceDownloadSerializer(
    serializers.Serializer
):
    url = serializers.URLField(
        read_only=True,
    )

    expires_in = serializers.IntegerField(
        read_only=True,
    )