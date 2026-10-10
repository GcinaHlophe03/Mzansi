from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from apps.bookings.models import BookingHold

from apps.bookings.exceptions import (
    BookingConflict,
    BookingHoldExpired,
    ResourceUnavailable,
)
from apps.bookings.models import (
    AvailabilityException,
    AvailabilityRule,
    BookableResource,
    BookableServiceResource,
    Booking,
    BookingHold,
)


def calculate_deposit(
    *,
    bookable_service,
    amount,
):
    if (
        bookable_service.deposit_type
        == bookable_service.DepositType.NONE
    ):
        return Decimal("0.00")

    if (
        bookable_service.deposit_type
        == bookable_service.DepositType.FIXED
    ):
        return (
            bookable_service.deposit_value
            or Decimal("0.00")
        )

    percentage = (
        bookable_service.deposit_value
        or Decimal("0.00")
    )

    return (
        amount
        * percentage
        / Decimal("100")
    )


def resource_is_available(
    *,
    resource,
    start_at,
    end_at,
):
    tz = ZoneInfo(resource.timezone)

    start_local = timezone.localtime(
        start_at,
        tz,
    )

    end_local = timezone.localtime(
        end_at,
        tz,
    )

    if start_local.date() != end_local.date():
        return False

    exceptions = (
        AvailabilityException.objects
        .filter(
            resource=resource,
            starts_at__lt=end_at,
            ends_at__gt=start_at,
        )
    )

    if exceptions.filter(
        is_available=False
    ).exists():
        return False

    if exceptions.filter(
        is_available=True,
        starts_at__lte=start_at,
        ends_at__gte=end_at,
    ).exists():
        return True

    date = start_local.date()

    rules = AvailabilityRule.objects.filter(
        resource=resource,
        weekday=start_local.weekday(),
        is_active=True,
        start_time__lte=start_local.time(),
        end_time__gte=end_local.time(),
    ).filter(
        Q(effective_from__isnull=True)
        | Q(effective_from__lte=date)
    ).filter(
        Q(effective_until__isnull=True)
        | Q(effective_until__gte=date)
    )

    return rules.exists()


@transaction.atomic
def create_booking_hold(
    *,
    bookable_service,
    resource,
    customer,
    start_at,
    end_at,
    attendees=1,
    hold_minutes=15,
):
    resource = (
        BookableResource.objects
        .select_for_update()
        .get(pk=resource.pk)
    )

    if resource.status != (
        BookableResource.Status.ACTIVE
    ):
        raise ResourceUnavailable(
            "Resource is unavailable."
        )

    if attendees > resource.capacity:
        raise ResourceUnavailable(
            "Resource capacity is too small."
        )

    if not BookableServiceResource.objects.filter(
        bookable_service=bookable_service,
        resource=resource,
    ).exists():
        raise ResourceUnavailable(
            "Resource is not assigned to this service."
        )

    if not resource_is_available(
        resource=resource,
        start_at=start_at,
        end_at=end_at,
    ):
        raise ResourceUnavailable(
            "Resource is not available during "
            "the requested time."
        )

    overlapping_bookings = (
        Booking.objects
        .filter(
            resource=resource,
            start_at__lt=end_at,
            end_at__gt=start_at,
            status__in=[
                Booking.Status.PENDING,
                Booking.Status.CONFIRMED,
                Booking.Status.IN_PROGRESS,
            ],
        )
        .exists()
    )

    if overlapping_bookings:
        raise BookingConflict(
            "Resource already has a booking."
        )

    active_hold_exists = (
        BookingHold.objects
        .filter(
            resource=resource,
            start_at__lt=end_at,
            end_at__gt=start_at,
            status=BookingHold.Status.ACTIVE,
            expires_at__gt=timezone.now(),
        )
        .exists()
    )

    if active_hold_exists:
        raise BookingConflict(
            "Resource is temporarily reserved."
        )

    amount = (
        bookable_service
        .service
        .offering
        .base_price
        or Decimal("0.00")
    )

    deposit = calculate_deposit(
        bookable_service=bookable_service,
        amount=amount,
    )

    return BookingHold.objects.create(
        bookable_service=bookable_service,
        resource=resource,
        customer=customer,
        start_at=start_at,
        end_at=end_at,
        attendees=attendees,
        quoted_price=amount,
        deposit_due=deposit,
        expires_at=(
            timezone.now()
            + timedelta(
                minutes=hold_minutes
            )
        ),
    )


@transaction.atomic
def confirm_booking_hold(
    *,
    hold,
):
    hold = (
        BookingHold.objects
        .select_for_update()
        .select_related(
            "bookable_service",
            "resource",
        )
        .get(pk=hold.pk)
    )

    if hold.status != (
        BookingHold.Status.ACTIVE
    ):
        raise BookingHoldExpired(
            "Booking hold is no longer active."
        )

    if hold.expires_at <= timezone.now():
        hold.status = (
            BookingHold.Status.EXPIRED
        )
        hold.save(
            update_fields=["status"]
        )

        raise BookingHoldExpired(
            "Booking hold has expired."
        )

    booking_status = (
        Booking.Status.PENDING
        if hold.bookable_service.requires_confirmation
        else Booking.Status.CONFIRMED
    )

    booking = Booking.objects.create(
        bookable_service=hold.bookable_service,
        resource=hold.resource,
        customer=hold.customer,
        start_at=hold.start_at,
        end_at=hold.end_at,
        attendees=hold.attendees,
        total_amount=hold.quoted_price,
        deposit_amount=hold.deposit_due,
        currency=(
            hold.bookable_service
            .service
            .offering
            .currency
        ),
        status=booking_status,
        confirmed_at=(
            timezone.now()
            if booking_status
            == Booking.Status.CONFIRMED
            else None
        ),
    )

    hold.status = (
        BookingHold.Status.CONVERTED
    )

    hold.save(
        update_fields=["status"]
    )

    return booking

@transaction.atomic
def expire_booking_hold(
    *,
    hold,
):
    """
    Expire one booking hold safely.

    Returns True only when this call changes
    an ACTIVE expired hold to EXPIRED.
    """

    hold = (
        BookingHold.objects
        .select_for_update()
        .get(pk=hold.pk)
    )

    if (
        hold.status
        != BookingHold.Status.ACTIVE
    ):
        return False

    if hold.expires_at > timezone.now():
        return False

    hold.status = (
        BookingHold.Status.EXPIRED
    )

    hold.save(
        update_fields=[
            "status",
        ]
    )

    return True