from celery import shared_task

from django.utils import timezone

from apps.bookings.models import (
    BookingHold,
)
from apps.bookings.services.booking_service import (
    expire_booking_hold,
)


@shared_task
def expire_booking_holds():
    """
    Expire temporary booking holds whose
    expiry time has passed.
    """

    now = timezone.now()

    hold_ids = list(
        BookingHold.objects
        .filter(
            status=(
                BookingHold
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

    checked = len(
        hold_ids
    )

    expired = 0
    skipped = 0

    for hold_id in hold_ids:
        try:
            hold = (
                BookingHold.objects
                .get(
                    pk=hold_id
                )
            )

            if expire_booking_hold(
                hold=hold
            ):
                expired += 1
            else:
                skipped += 1

        except BookingHold.DoesNotExist:
            skipped += 1

    return {
        "checked": checked,
        "expired": expired,
        "skipped": skipped,
    }