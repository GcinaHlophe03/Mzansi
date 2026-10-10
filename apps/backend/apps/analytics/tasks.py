from datetime import date, timedelta

from celery import shared_task
from django.utils import timezone

from apps.analytics.services.analytics_service import (
    rebuild_vendor_metrics,
)
from apps.vendors.models import Vendor


@shared_task
def rebuild_daily_vendor_analytics(
    date_string=None,
):
    """
    Rebuild daily analytics for all vendors.

    If no date is supplied, yesterday is rebuilt because
    that day is already complete.
    """

    if date_string:
        target_date = date.fromisoformat(
            date_string
        )

    else:
        target_date = (
            timezone.localdate()
            - timedelta(days=1)
        )

    vendor_ids = list(
        Vendor.objects.values_list(
            "id",
            flat=True,
        )
    )

    rebuilt = 0
    failed = 0

    for vendor_id in vendor_ids:
        try:
            vendor = Vendor.objects.get(
                pk=vendor_id
            )

            rebuild_vendor_metrics(
                vendor=vendor,
                date=target_date,
            )

            rebuilt += 1

        except Exception:
            failed += 1

    return {
        "date": target_date.isoformat(),
        "vendors": len(vendor_ids),
        "rebuilt": rebuilt,
        "failed": failed,
    }