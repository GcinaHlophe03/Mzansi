import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.offerings.models import Offering


class DigitalProduct(models.Model):
    class DeliveryType(models.TextChoices):
        DOWNLOAD = "DOWNLOAD", "Download"
        LICENSE = "LICENSE", "Licence"
        DOWNLOAD_AND_LICENSE = (
            "DOWNLOAD_AND_LICENSE",
            "Download + Licence",
        )
        EXTERNAL_ACCESS = (
            "EXTERNAL_ACCESS",
            "External Access",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    offering = models.OneToOneField(
        Offering,
        on_delete=models.CASCADE,
        related_name="digital_product",
    )

    delivery_type = models.CharField(
        max_length=30,
        choices=DeliveryType.choices,
        default=DeliveryType.DOWNLOAD,
    )

    max_downloads_per_entitlement = (
        models.PositiveIntegerField(
            null=True,
            blank=True,
            help_text="Blank means unlimited.",
        )
    )

    entitlement_lifetime_days = (
        models.PositiveIntegerField(
            null=True,
            blank=True,
        )
    )

    requires_license_key = (
        models.BooleanField(
            default=False,
        )
    )

    external_access_url = models.URLField(
        blank=True,
    )

    class Meta:
        db_table = "digital_goods_product"

    def clean(self):
        if (
            self.offering_id
            and self.offering.offering_type
            != Offering
            .OfferingType
            .DIGITAL_PRODUCT
        ):
            raise ValidationError(
                "DigitalProduct requires a "
                "DIGITAL_PRODUCT Offering."
            )


class DigitalAsset(models.Model):
    """
    Metadata only.

    Stage 33 will put the actual file into
    private object storage.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    digital_product = models.ForeignKey(
        DigitalProduct,
        on_delete=models.CASCADE,
        related_name="assets",
    )

    name = models.CharField(
        max_length=255,
    )

    storage_key = models.CharField(
      max_length=1024,
      unique=True,
    )

    quarantined_upload = models.OneToOneField(
    "uploads.QuarantinedUpload",
    on_delete=models.PROTECT,
    null=True,
    blank=True,
    related_name="digital_asset",
)

    original_filename = models.CharField(
        max_length=255,
    )

    mime_type = models.CharField(
        max_length=150,
        blank=True,
    )

    file_size_bytes = (
        models.PositiveBigIntegerField(
            null=True,
            blank=True,
        )
    )

    checksum_sha256 = models.CharField(
        max_length=64,
        blank=True,
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    is_active = models.BooleanField(
        default=True,
    )

    class Meta:
        db_table = "digital_goods_asset"

        ordering = [
            "sort_order",
            "name",
        ]


class DigitalEntitlement(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="digital_entitlements",
    )

    digital_product = models.ForeignKey(
        DigitalProduct,
        on_delete=models.PROTECT,
        related_name="entitlements",
    )

    source_reference = models.CharField(
        max_length=255,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    granted_at = models.DateTimeField(
        auto_now_add=True,
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    max_downloads = (
        models.PositiveIntegerField(
            null=True,
            blank=True,
        )
    )

    downloads_used = (
        models.PositiveIntegerField(
            default=0,
        )
    )

    class Meta:
        db_table = "digital_goods_entitlement"

        constraints = [
            models.UniqueConstraint(
                fields=["source_reference"],
                condition=~Q(
                    source_reference=""
                ),
                name="unique_digital_source_reference",
            ),
        ]


class DigitalLicense(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    entitlement = models.OneToOneField(
        DigitalEntitlement,
        on_delete=models.CASCADE,
        related_name="license",
    )

    key_hash = models.CharField(
        max_length=255,
    )

    key_last4 = models.CharField(
        max_length=4,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "digital_goods_license"


class DigitalDownloadEvent(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    entitlement = models.ForeignKey(
        DigitalEntitlement,
        on_delete=models.CASCADE,
        related_name="download_events",
    )

    asset = models.ForeignKey(
        DigitalAsset,
        on_delete=models.PROTECT,
        related_name="download_events",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "digital_goods_download_event"
        ordering = ["-created_at"]