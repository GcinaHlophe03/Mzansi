from celery import shared_task

from django.utils import timezone

from apps.inventory.exceptions import (
    ReservationAlreadyProcessed,
)
from apps.inventory.models import (
    StockReservation,
)
from apps.inventory.services.inventory_service import (
    release_reservation,
)


@shared_task
def expire_stock_reservations():
    """
    Expire temporary stock reservations whose
    hold period has elapsed.

    Actual inventory mutation remains inside the
    inventory service layer.
    """

    now = timezone.now()

    reservation_ids = list(
        StockReservation.objects
        .filter(
            status=(
                StockReservation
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
    skipped = 0
    failed = 0

    for reservation_id in reservation_ids:
        try:
            reservation = (
                StockReservation.objects
                .get(
                    pk=reservation_id
                )
            )

            release_reservation(
                reservation=reservation,
                expired=True,
            )

            expired += 1

        except StockReservation.DoesNotExist:
            skipped += 1

        except ReservationAlreadyProcessed:
            # Another process may have consumed or
            # released it between discovery and locking.
            skipped += 1

        except Exception:
            failed += 1

    return {
        "checked": len(
            reservation_ids
        ),
        "expired": expired,
        "skipped": skipped,
        "failed": failed,
    }