from rest_framework import (
    serializers,
)

from apps.common.files.validators import (
    validate_private_attachment,
)
from apps.quotes.models import (
    QuoteRequestAttachment,
)


class QuoteRequestAttachmentSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = (
            QuoteRequestAttachment
        )

        fields = [
            "id",
            "original_filename",
            "created_at",
        ]

        read_only_fields = fields


class QuoteAttachmentUploadSerializer(
    serializers.Serializer
):
    file = serializers.FileField(
        validators=[
            validate_private_attachment,
        ]
    )


class QuoteAttachmentDownloadSerializer(
    serializers.Serializer
):
    url = serializers.URLField(
        read_only=True,
    )

    expires_in = serializers.IntegerField(
        read_only=True,
    )