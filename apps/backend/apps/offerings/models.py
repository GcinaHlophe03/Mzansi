import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.catalog.models import Category
from apps.stores.models import Store

from apps.common.files.paths import (
    offering_media_upload_path,
)
from apps.offerings.storage import offering_media_storage
from apps.common.files.validators import (
    validate_public_media,
)


class Offering(models.Model):
    """
    Universal marketplace listing.

    Specialised domains attach their behaviour to this
    model later.

    Examples:

        Offering(type=PHYSICAL_PRODUCT)
            -> Product

        Offering(type=SERVICE)
            -> Service

        Offering(type=BOOKABLE_SERVICE)
            -> BookableService

        Offering(type=RENTAL)
            -> RentalOffering

        Offering(type=DIGITAL_PRODUCT)
            -> DigitalProduct
    """

    class OfferingType(models.TextChoices):
        PHYSICAL_PRODUCT = (
            "PHYSICAL_PRODUCT",
            "Physical Product",
        )

        SERVICE = (
            "SERVICE",
            "Service",
        )

        BOOKABLE_SERVICE = (
            "BOOKABLE_SERVICE",
            "Bookable Service",
        )

        RENTAL = (
            "RENTAL",
            "Rental",
        )

        DIGITAL_PRODUCT = (
            "DIGITAL_PRODUCT",
            "Digital Product",
        )

    class PricingType(models.TextChoices):
        FIXED = (
            "FIXED",
            "Fixed Price",
        )

        STARTING_FROM = (
            "STARTING_FROM",
            "Starting From",
        )

        HOURLY = (
            "HOURLY",
            "Hourly",
        )

        QUOTE_REQUIRED = (
            "QUOTE_REQUIRED",
            "Quote Required",
        )

        VARIABLE = (
            "VARIABLE",
            "Variable",
        )

        FREE = (
            "FREE",
            "Free",
        )

        PACKAGE = (
           "PACKAGE",
           "Package",
        )

    class Status(models.TextChoices):
        DRAFT = (
            "DRAFT",
            "Draft",
        )

        ACTIVE = (
            "ACTIVE",
            "Active",
        )

        PAUSED = (
            "PAUSED",
            "Paused",
        )

        ARCHIVED = (
            "ARCHIVED",
            "Archived",
        )

    class ModerationStatus(models.TextChoices):
        NOT_REQUIRED = (
            "NOT_REQUIRED",
            "Not Required",
        )

        PENDING = (
            "PENDING",
            "Pending Review",
        )

        APPROVED = (
            "APPROVED",
            "Approved",
        )

        REJECTED = (
            "REJECTED",
            "Rejected",
        )

        FLAGGED = (
            "FLAGGED",
            "Flagged",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    store = models.ForeignKey(
        Store,
        on_delete=models.CASCADE,
        related_name="offerings",
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="offerings",
    )

    offering_type = models.CharField(
        max_length=30,
        choices=OfferingType.choices,
    )

    title = models.CharField(
        max_length=255,
    )

    slug = models.SlugField(
        max_length=255,
    )

    short_description = models.CharField(
        max_length=500,
        blank=True,
    )

    description = models.TextField(
        blank=True,
    )

    pricing_type = models.CharField(
        max_length=30,
        choices=PricingType.choices,
        default=PricingType.FIXED,
    )

    base_price = models.DecimalField(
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
        default=Status.DRAFT,
    )

    moderation_status = models.CharField(
        max_length=30,
        choices=ModerationStatus.choices,
        default=ModerationStatus.NOT_REQUIRED,
    )

    seo_title = models.CharField(
        max_length=255,
        blank=True,
    )

    seo_description = models.CharField(
        max_length=320,
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_offerings",
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    archived_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "offerings_offering"

        ordering = [
            "-created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "store",
                    "slug",
                ],
                name="unique_store_offering_slug",
            ),

            models.CheckConstraint(
                condition=(
                    Q(base_price__isnull=True)
                    | Q(base_price__gte=0)
                ),
                name="offering_base_price_non_negative",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "store",
                    "status",
                ],
                name="offering_store_status_idx",
            ),

            models.Index(
                fields=[
                    "category",
                    "status",
                ],
                name="offering_category_status_idx",
            ),

            models.Index(
                fields=[
                    "offering_type",
                    "status",
                ],
                name="offering_type_status_idx",
            ),
        ]

    def save(
        self,
        *args,
        **kwargs,
    ):
        self.currency = (
            self.currency.strip().upper()
        )

        super().save(
            *args,
            **kwargs,
        )

    def __str__(self):
        return self.title


class OfferingMedia(models.Model):
    """
    Public/media assets used to present an Offering.

    This is NOT used for private digital downloads or
    vendor verification documents.
    """

    class MediaType(models.TextChoices):
        IMAGE = (
            "IMAGE",
            "Image",
        )

        VIDEO = (
            "VIDEO",
            "Video",
        )

        OTHER = (
            "OTHER",
            "Other",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    offering = models.ForeignKey(
        Offering,
        on_delete=models.CASCADE,
        related_name="media",
    )

    media_type = models.CharField(
        max_length=20,
        choices=MediaType.choices,
        default=MediaType.IMAGE,
    )

    file = models.FileField(
    upload_to=(
        offering_media_upload_path
    ),
    storage=offering_media_storage,
    validators=[
        validate_public_media,
    ],
    )

    alt_text = models.CharField(
        max_length=255,
        blank=True,
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    is_primary = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "offerings_media"

        ordering = [
            "sort_order",
            "created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["offering"],
                condition=Q(
                    is_primary=True,
                ),
                name="unique_primary_media_per_offering",
            ),
        ]

    def save(
        self,
        *args,
        **kwargs,
    ):
        if (
            self.offering_id
            and self.is_primary
        ):
            OfferingMedia.objects.filter(
                offering_id=self.offering_id,
                is_primary=True,
            ).exclude(
                pk=self.pk,
            ).update(
                is_primary=False,
            )

        super().save(
            *args,
            **kwargs,
        )

    def __str__(self):
        return (
            f"{self.offering.title} - "
            f"{self.media_type}"
        )