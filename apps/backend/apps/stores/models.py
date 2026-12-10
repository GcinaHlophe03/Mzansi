import uuid

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Upper

from apps.vendors.models import Vendor

from apps.common.files.paths import (
    store_banner_upload_path,
    store_logo_upload_path,
)
from apps.stores.photo_storage import store_photo_storage
from apps.common.files.validators import (
    validate_public_image,
)


def directory_search_vector():
    return (
        SearchVector("name", weight="A", config="english")
        + SearchVector("short_description", "description", weight="B", config="english")
        + SearchVector("city", "province", weight="C", config="english")
    )


class Store(models.Model):
    """
    Public marketplace storefront owned by a Vendor.

    A Vendor may eventually own multiple stores,
    depending on its subscription plan.
    """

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

        SUSPENDED = (
            "SUSPENDED",
            "Suspended",
        )

        ARCHIVED = (
            "ARCHIVED",
            "Archived",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="stores",
    )

    category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="directory_stores",
    )

    name = models.CharField(
        max_length=255,
    )

    slug = models.SlugField(
        max_length=255,
        unique=True,
    )

    description = models.TextField(
        blank=True,
    )

    short_description = models.CharField(
        max_length=300,
        blank=True,
    )

    class DirectoryType(models.TextChoices):
        SHOP = "SHOP", "Shop"
        SERVICES = "SERVICES", "Service business"
        RESTAURANT = "RESTAURANT", "Food and hospitality"
        MIXED = "MIXED", "Products and services"

    directory_type = models.CharField(max_length=20, choices=DirectoryType.choices, blank=True)
    class DirectoryReviewState(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        CHANGES = "CHANGES", "Changes requested"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    directory_authorized_at = models.DateTimeField(null=True, blank=True, editable=False)
    directory_submitted_at = models.DateTimeField(null=True, blank=True, editable=False)
    directory_review_state = models.CharField(
        max_length=12, choices=DirectoryReviewState.choices,
        default=DirectoryReviewState.DRAFT, editable=False,
    )
    directory_review_note = models.TextField(blank=True, editable=False)

    city = models.CharField(max_length=150, blank=True)
    province = models.CharField(max_length=150, blank=True)
    street_address = models.CharField(max_length=255, blank=True)

    website_url = models.URLField(blank=True)
    feature_priority = models.PositiveIntegerField(null=True, blank=True)

    support_email = models.EmailField(
        blank=True,
    )

    support_phone = models.CharField(
        max_length=32,
        blank=True,
    )

    whatsapp_number = models.CharField(
        max_length=16,
        blank=True,
        validators=[RegexValidator(r"\A\+[1-9][0-9]{7,14}\Z", "Enter a number with its international dialling code.")],
    )

    logo = models.ImageField(
    upload_to=(
        store_logo_upload_path
    ),
    storage=store_photo_storage,
    validators=[
        validate_public_image,
    ],
    null=True,
    blank=True,
)

    banner = models.ImageField(
    upload_to=(
        store_banner_upload_path
    ),
    storage=store_photo_storage,
    validators=[
        validate_public_image,
    ],
    null=True,
    blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    is_primary = models.BooleanField(
        default=False,
    )

    return_policy = models.TextField(
        blank=True,
    )

    shipping_policy = models.TextField(
        blank=True,
    )

    service_policy = models.TextField(
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_stores",
    )

    published_at = models.DateTimeField(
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
        db_table = "stores_store"

        ordering = [
            "-created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["vendor"],
                condition=Q(
                    is_primary=True,
                ),
                name="unique_primary_store_per_vendor",
            ),
        ]

        indexes = [
            GinIndex(directory_search_vector(), name="store_directory_search_gin"),
            models.Index(Upper("city"), Upper("province"), name="store_directory_location_idx"),
            models.Index(
                fields=[
                    "vendor",
                    "status",
                ],
                name="store_vendor_status_idx",
            ),
            models.Index(
                fields=["status"],
                name="store_status_idx",
            ),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        """
        Ensure only one store for a Vendor is marked
        as the primary store.
        """

        if (
            self.vendor_id
            and self.is_primary
        ):
            Store.objects.filter(
                vendor_id=self.vendor_id,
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


class StoreOperatingHour(models.Model):
    """
    Standard storefront operating/support hours.

    Booking availability will be handled separately
    by the bookings domain later.
    """

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    store = models.ForeignKey(
        Store,
        on_delete=models.CASCADE,
        related_name="operating_hours",
    )

    weekday = models.PositiveSmallIntegerField(
        choices=Weekday.choices,
    )

    opens_at = models.TimeField(
        null=True,
        blank=True,
    )

    closes_at = models.TimeField(
        null=True,
        blank=True,
    )

    is_closed = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "stores_operating_hour"

        ordering = [
            "weekday",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "store",
                    "weekday",
                ],
                name="unique_store_weekday",
            ),
        ]

    def __str__(self):
        return (
            f"{self.store.name} - "
            f"{self.get_weekday_display()}"
        )

class DirectoryPhoto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    data = models.BinaryField(max_length=256 * 1024)


class DirectoryListing(models.Model):
    class Type(models.TextChoices):
        PRODUCT = "PRODUCT", "Product"
        SERVICE = "SERVICE", "Service"

    class PriceType(models.TextChoices):
        FIXED = "FIXED", "Fixed price"
        FROM = "FROM", "Starting from"
        QUOTE = "QUOTE", "Ask for a quote"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="directory_listings")
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    listing_type = models.CharField(max_length=12, choices=Type.choices)
    stock_quantity = models.PositiveIntegerField(null=True, blank=True)
    price_type = models.CharField(max_length=12, choices=PriceType.choices)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    image = models.ImageField(
        upload_to="directory/listings/", storage=store_photo_storage,
        validators=[validate_public_image], blank=True,
    )
    is_visible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=(Q(price_type="QUOTE", price__isnull=True)
                           | Q(price_type__in=["FIXED", "FROM"], price__isnull=False, price__gte=0)),
                name="directory_listing_valid_price",
            ),
        ]


class DirectoryReview(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Approved"
        CHANGES = "CHANGES", "Changes requested"
        REJECTED = "REJECTED", "Rejected"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="directory_reviews")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    decision = models.CharField(max_length=12, choices=Decision.choices)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]


class DirectoryPromotion(models.Model):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="directory_promotions")
    title = models.CharField(max_length=100)
    description = models.CharField(max_length=240, blank=True)
    is_visible = models.BooleanField(default=True)
    homepage_rank = models.PositiveIntegerField(null=True, blank=True)
    managed_by_staff = models.BooleanField(default=False)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(starts_at__isnull=True) | models.Q(ends_at__isnull=True)
                | models.Q(ends_at__gt=models.F("starts_at")),
                name="directory_promotion_valid_dates",
            ),
        ]
