from celery import shared_task

from django.utils import timezone

from apps.rentals.models import (
    RentalHold,
)
from apps.rentals.services.rental_service import (
    expire_rental_hold,
)


@shared_task
def expire_rental_holds():
    """
    Expire rental holds whose temporary lock
    period has elapsed.
    """

    now = timezone.now()

    hold_ids = list(
        RentalHold.objects
        .filter(
            status=(
                RentalHold
                .Status
                .ACTIVE
            ),
            expires_at__lte=now,
        )
        .values_list(
            "id",
            flat=True,
        )[:500]
    )

    expired = 0

    for hold_id in hold_ids:
        try:
            hold = RentalHold.objects.get(
                pk=hold_id
            )

            if expire_rental_hold(
                hold=hold
            ):
                expired += 1

        except RentalHold.DoesNotExist:
            continue

    return {
        "checked": len(
            hold_ids
        ),
        "expired": expired,
    }