import uuid

from django.conf import settings
from django.db import models

from apps.common.files.paths import (
    quote_attachment_upload_path,
)
from apps.common.files.storage import (
    private_storage,
)
from apps.common.files.validators import (
    validate_private_attachment,
)
from apps.service_offerings.models import (
    Service,
)


class QuoteRequest(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        QUOTED = "QUOTED", "Quoted"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        related_name="quote_requests",
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="quote_requests",
    )

    description = models.TextField()

    preferred_start_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    preferred_end_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    service_address_snapshot = (
        models.JSONField(
            default=dict,
            blank=True,
        )
    )

    customer_budget = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "quotes_request"


class QuoteRequestAttachment(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    quote_request = models.ForeignKey(
        QuoteRequest,
        on_delete=models.CASCADE,
        related_name="attachments",
    )

    file = models.FileField(
    upload_to=(
        quote_attachment_upload_path
    ),
    storage=private_storage,
    validators=[
        validate_private_attachment,
    ],
    max_length=1024,
    null=True,
    blank=True,
)

    quarantined_upload = models.OneToOneField(
    "uploads.QuarantinedUpload",
    on_delete=models.PROTECT,
    null=True,
    blank=True,
    related_name="quote_request_attachment",
)

    original_filename = models.CharField(
        max_length=255,
        blank=True,
    )

    mime_type = models.CharField(
    max_length=255,
    blank=True,
)

    file_size_bytes = models.PositiveBigIntegerField(
    null=True,
    blank=True,
)

    checksum_sha256 = models.CharField(
    max_length=64,
    blank=True,
)

    created_at = models.DateTimeField(
        auto_now_add=True,
    )


class Quote(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SENT = "SENT", "Sent"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        EXPIRED = "EXPIRED", "Expired"
        SUPERSEDED = "SUPERSEDED", "Superseded"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    quote_request = models.ForeignKey(
        QuoteRequest,
        on_delete=models.CASCADE,
        related_name="quotes",
    )

    version = models.PositiveIntegerField()

    labour_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    materials_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    other_fees = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    tax_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    terms = models.TextField(
        blank=True,
    )

    valid_until = models.DateTimeField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_quotes",
    )

    sent_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "quotes_quote"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "quote_request",
                    "version",
                ],
                name="unique_quote_version",
            ),
        ]


class QuoteLineItem(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    quote = models.ForeignKey(
        Quote,
        on_delete=models.CASCADE,
        related_name="line_items",
    )

    description = models.CharField(
        max_length=255,
    )

    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=1,
    )

    unit_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    line_total = models.DecimalField(
        max_digits=14,
        decimal_places=2,
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    class Meta:
        db_table = "quotes_line_item"