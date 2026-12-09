import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.vendors.models import Vendor

from apps.common.files.paths import (
    store_banner_upload_path,
    store_logo_upload_path,
)
from apps.stores.photo_storage import store_photo_storage
from apps.common.files.validators import (
    validate_public_image,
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

    city = models.CharField(max_length=150, blank=True)
    province = models.CharField(max_length=150, blank=True)
    website_url = models.URLField(blank=True)

    support_email = models.EmailField(
        blank=True,
    )

    support_phone = models.CharField(
        max_length=32,
        blank=True,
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
