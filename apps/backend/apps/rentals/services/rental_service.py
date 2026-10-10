import math
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.rentals.models import (
    RentalHold,
    RentalReservation,
    RentalUnit,
    RentalUnitBlock,
)


def calculate_billable_units(
    *,
    rental,
    start_at,
    end_at,
):
    seconds = (
        end_at - start_at
    ).total_seconds()

    if seconds <= 0:
        raise ValueError(
            "Rental end must be after start."
        )

    if rental.pricing_unit == (
        rental.PricingUnit.HOUR
    ):
        units = math.ceil(
            seconds / 3600
        )

    elif rental.pricing_unit == (
        rental.PricingUnit.DAY
    ):
        units = math.ceil(
            seconds / 86400
        )

    elif rental.pricing_unit == (
        rental.PricingUnit.WEEK
    ):
        units = math.ceil(
            seconds / (86400 * 7)
        )

    else:
        # Month is currently treated as a
        # 30-day rental billing unit.
        units = math.ceil(
            seconds / (86400 * 30)
        )

    units = max(
        units,
        rental.minimum_units,
    )

    if (
        rental.maximum_units is not None
        and units > rental.maximum_units
    ):
        raise ValueError(
            "Rental exceeds maximum duration."
        )

    return units


@transaction.atomic
def create_rental_hold(
    *,
    rental,
    unit,
    customer,
    start_at,
    end_at,
    hold_minutes=15,
):
    unit = (
        RentalUnit.objects
        .select_for_update()
        .get(pk=unit.pk)
    )

    if unit.status != (
        RentalUnit.Status.AVAILABLE
    ):
        raise ValueError(
            "Rental unit is unavailable."
        )

    if RentalUnitBlock.objects.filter(
        unit=unit,
        starts_at__lt=end_at,
        ends_at__gt=start_at,
    ).exists():
        raise ValueError(
            "Rental unit is blocked for this period."
        )

    if RentalReservation.objects.filter(
        unit=unit,
        start_at__lt=end_at,
        end_at__gt=start_at,
        status__in=[
            RentalReservation.Status.PENDING,
            RentalReservation.Status.CONFIRMED,
            RentalReservation.Status.ACTIVE,
        ],
    ).exists():
        raise ValueError(
            "Rental unit is already reserved."
        )

    if RentalHold.objects.filter(
        unit=unit,
        start_at__lt=end_at,
        end_at__gt=start_at,
        status=RentalHold.Status.ACTIVE,
        expires_at__gt=timezone.now(),
    ).exists():
        raise ValueError(
            "Rental unit is temporarily held."
        )

    units = calculate_billable_units(
        rental=rental,
        start_at=start_at,
        end_at=end_at,
    )

    price = (
        rental.offering.base_price
        or Decimal("0.00")
    )

    rental_amount = (
        price * units
    )

    return RentalHold.objects.create(
        rental=rental,
        unit=unit,
        customer=customer,
        start_at=start_at,
        end_at=end_at,
        billable_units=units,
        rental_amount=rental_amount,
        deposit_amount=(
            rental.security_deposit
        ),
        expires_at=(
            timezone.now()
            + timedelta(
                minutes=hold_minutes
            )
        ),
    )


@transaction.atomic
def confirm_rental_hold(
    *,
    hold,
):
    hold = (
        RentalHold.objects
        .select_for_update()
        .get(pk=hold.pk)
    )

    if (
        hold.status
        != RentalHold.Status.ACTIVE
        or hold.expires_at
        <= timezone.now()
    ):
        raise ValueError(
            "Rental hold is no longer valid."
        )

    reservation = (
        RentalReservation.objects.create(
            rental=hold.rental,
            unit=hold.unit,
            customer=hold.customer,
            start_at=hold.start_at,
            end_at=hold.end_at,
            pricing_unit=(
                hold.rental.pricing_unit
            ),
            billable_units=(
                hold.billable_units
            ),
            rental_amount=(
                hold.rental_amount
            ),
            deposit_amount=(
                hold.deposit_amount
            ),
            total_due=(
                hold.rental_amount
                + hold.deposit_amount
            ),
            currency=(
                hold.rental
                .offering
                .currency
            ),
            status=(
                RentalReservation
                .Status
                .CONFIRMED
            ),
        )
    )

    hold.status = (
        RentalHold.Status.CONVERTED
    )

    hold.save(
        update_fields=["status"]
    )

    return reservation

@transaction.atomic
def expire_rental_hold(
    *,
    hold,
):
    """
    Expire one rental hold safely.

    Returns True only when this call actually changes
    an ACTIVE expired hold to EXPIRED.
    """

    hold = (
        RentalHold.objects
        .select_for_update()
        .get(pk=hold.pk)
    )

    if (
        hold.status
        != RentalHold.Status.ACTIVE
    ):
        return False

    if hold.expires_at > timezone.now():
        return False

    hold.status = (
        RentalHold.Status.EXPIRED
    )

    hold.save(
        update_fields=[
            "status",
        ]
    )

    return True