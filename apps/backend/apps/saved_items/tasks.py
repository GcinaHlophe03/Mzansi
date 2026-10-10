from celery import shared_task

from apps.saved_items.models import (
    OfferingAlert,
)
from apps.saved_items.services.saved_item_service import (
    process_offering_alert,
)


@shared_task
def process_offering_alerts():
    """
    Evaluate active price-drop and back-in-stock
    alerts.
    """

    alert_ids = list(
        OfferingAlert.objects
        .filter(
            is_active=True
        )
        .values_list(
            "id",
            flat=True,
        )[:500]
    )

    triggered = 0
    failed = 0

    for alert_id in alert_ids:
        try:
            alert = OfferingAlert.objects.get(
                pk=alert_id
            )

            if process_offering_alert(
                alert=alert
            ):
                triggered += 1

        except OfferingAlert.DoesNotExist:
            continue

        except Exception:
            failed += 1

    return {
        "checked": len(alert_ids),
        "triggered": triggered,
        "failed": failed,
    }