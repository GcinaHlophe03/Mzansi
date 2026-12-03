import uuid

from django.conf import settings
from django.db import models


class QuarantinedUpload(models.Model):
    """
    Tracks an untrusted uploaded object from initial quarantine through
    malware scanning and promotion into trusted private storage.

    CLEAN means:
        1. malware scanning succeeded, and
        2. the object was successfully promoted to private storage.

    Quarantined objects must never be exposed directly to users.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SCANNING = "SCANNING", "Scanning"
        CLEAN = "CLEAN", "Clean"
        INFECTED = "INFECTED", "Infected"
        ERROR = "ERROR", "Error"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    purpose = models.CharField(
        max_length=64,
        db_index=True,
        help_text=(
            "Domain purpose such as kyc, quote_attachment, "
            "report_evidence or digital_asset."
        ),
    )

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    quarantine_key = models.CharField(
        max_length=1024,
        unique=True,
    )

    destination_key = models.CharField(
        max_length=1024,
        unique=True,
        help_text=(
            "Final trusted private-storage key used after a clean scan."
        ),
    )

    original_filename = models.CharField(
        max_length=255,
    )

    mime_type = models.CharField(
        max_length=255,
        blank=True,
    )

    size_bytes = models.PositiveBigIntegerField(
        default=0,
    )

    checksum_sha256 = models.CharField(
        max_length=64,
    )

    threat_name = models.CharField(
        max_length=255,
        blank=True,
    )

    last_error = models.TextField(
        blank=True,
    )

    attempt_count = models.PositiveIntegerField(
        default=0,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quarantined_uploads",
    )

    scan_started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    scan_token = models.UUIDField(
    null=True,
    blank=True,
    editable=False,
    )

    scanned_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    promoted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    workflow_finalized_at = models.DateTimeField(
    null=True,
    blank=True,
    editable=False,
   )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "quarantined_uploads"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["status", "created_at"],
                name="qupload_status_created",
            ),
            models.Index(
                fields=["purpose", "status"],
                name="qupload_purpose_status",
            ),
        ]

    def __str__(self):
        return (
            f"{self.id} "
            f"{self.purpose} "
            f"{self.status}"
        )