import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.offerings.models import Offering
from apps.service_offerings.models import Service
from apps.stores.models import Store
from apps.vendors.models import Vendor


class BookableService(models.Model):
    class DepositType(models.TextChoices):
        NONE = "NONE", "None"
        FIXED = "FIXED", "Fixed"
        PERCENTAGE = "PERCENTAGE", "Percentage"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    service = models.OneToOneField(
        Service,
        on_delete=models.CASCADE,
        related_name="booking_configuration",
    )

    default_duration_minutes = (
        models.PositiveIntegerField(
            default=60,
        )
    )

    slot_interval_minutes = (
        models.PositiveIntegerField(
            default=30,
        )
    )

    min_notice_minutes = (
        models.PositiveIntegerField(
            default=0,
        )
    )

    max_advance_days = (
        models.PositiveIntegerField(
            default=90,
        )
    )

    buffer_before_minutes = (
        models.PositiveIntegerField(
            default=0,
        )
    )

    buffer_after_minutes = (
        models.PositiveIntegerField(
            default=0,
        )
    )

    min_attendees = models.PositiveIntegerField(
        default=1,
    )

    max_attendees = models.PositiveIntegerField(
        default=1,
    )

    requires_confirmation = models.BooleanField(
        default=False,
    )

    deposit_type = models.CharField(
        max_length=20,
        choices=DepositType.choices,
        default=DepositType.NONE,
    )

    deposit_value = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    cancellation_cutoff_hours = (
        models.PositiveIntegerField(
            default=0,
        )
    )

    class Meta:
        db_table = "bookings_bookable_service"

    def clean(self):
        super().clean()

        if (
            self.service_id
            and self.service.offering.offering_type
            != Offering.OfferingType.BOOKABLE_SERVICE
        ):
            raise ValidationError(
                "BookableService requires a "
                "BOOKABLE_SERVICE Offering."
            )

        if (
            self.deposit_type
            == self.DepositType.PERCENTAGE
            and self.deposit_value is not None
            and (
                self.deposit_value < 0
                or self.deposit_value > 100
            )
        ):
            raise ValidationError(
                "Percentage deposit must be "
                "between 0 and 100."
            )


class BookableResource(models.Model):
    class ResourceType(models.TextChoices):
        PERSON = "PERSON", "Person"
        ROOM = "ROOM", "Room"
        EQUIPMENT = "EQUIPMENT", "Equipment"
        VEHICLE = "VEHICLE", "Vehicle"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"
        RETIRED = "RETIRED", "Retired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="booking_resources",
    )

    store = models.ForeignKey(
        Store,
        on_delete=models.CASCADE,
        related_name="booking_resources",
    )

    name = models.CharField(
        max_length=150,
    )

    resource_type = models.CharField(
        max_length=20,
        choices=ResourceType.choices,
    )

    capacity = models.PositiveIntegerField(
        default=1,
    )

    timezone = models.CharField(
        max_length=100,
        default="Africa/Johannesburg",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    class Meta:
        db_table = "bookings_resource"


class BookableServiceResource(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    bookable_service = models.ForeignKey(
        BookableService,
        on_delete=models.CASCADE,
        related_name="resource_links",
    )

    resource = models.ForeignKey(
        BookableResource,
        on_delete=models.CASCADE,
        related_name="service_links",
    )

    is_primary = models.BooleanField(
        default=False,
    )

    class Meta:
        db_table = "bookings_service_resource"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "bookable_service",
                    "resource",
                ],
                name="unique_bookable_service_resource",
            ),
        ]


class AvailabilityRule(models.Model):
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

    resource = models.ForeignKey(
        BookableResource,
        on_delete=models.CASCADE,
        related_name="availability_rules",
    )

    weekday = models.PositiveSmallIntegerField(
        choices=Weekday.choices,
    )

    start_time = models.TimeField()
    end_time = models.TimeField()

    effective_from = models.DateField(
        null=True,
        blank=True,
    )

    effective_until = models.DateField(
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    class Meta:
        db_table = "bookings_availability_rule"


class AvailabilityException(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    resource = models.ForeignKey(
        BookableResource,
        on_delete=models.CASCADE,
        related_name="availability_exceptions",
    )

    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    is_available = models.BooleanField(
        default=False,
    )

    reason = models.CharField(
        max_length=255,
        blank=True,
    )

    class Meta:
        db_table = "bookings_availability_exception"


class BookingHold(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CONVERTED = "CONVERTED", "Converted"
        RELEASED = "RELEASED", "Released"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    bookable_service = models.ForeignKey(
        BookableService,
        on_delete=models.CASCADE,
        related_name="holds",
    )

    resource = models.ForeignKey(
        BookableResource,
        on_delete=models.CASCADE,
        related_name="booking_holds",
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="booking_holds",
    )

    start_at = models.DateTimeField()
    end_at = models.DateTimeField()

    attendees = models.PositiveIntegerField(
        default=1,
    )

    quoted_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    deposit_due = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    expires_at = models.DateTimeField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "bookings_hold"


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No Show"
        RESCHEDULED = "RESCHEDULED", "Rescheduled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    bookable_service = models.ForeignKey(
        BookableService,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    resource = models.ForeignKey(
        BookableResource,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    start_at = models.DateTimeField()
    end_at = models.DateTimeField()

    attendees = models.PositiveIntegerField(
        default=1,
    )

    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    deposit_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
    )

    notes = models.TextField(
        blank=True,
    )

    confirmed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    cancelled_at = models.DateTimeField(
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
        db_table = "bookings_booking"