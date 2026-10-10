from django.db.models import Sum

from apps.analytics.models import (
    VendorDailyMetric,
)
from apps.subscriptions.constants import (
    FeatureKeys,
)
from apps.subscriptions.services.entitlement_service import (
    require_feature,
)


def get_vendor_basic_metrics(
    *,
    vendor,
    start_date,
    end_date,
):
    return (
        VendorDailyMetric.objects
        .filter(
            vendor=vendor,
            date__range=(
                start_date,
                end_date,
            ),
        )
        .aggregate(
            orders=Sum("orders"),
            units_sold=Sum(
                "units_sold"
            ),
            gross_revenue=Sum(
                "gross_revenue"
            ),
            vendor_net_revenue=Sum(
                "vendor_net_revenue"
            ),
        )
    )


def get_vendor_advanced_metrics(
    *,
    vendor,
    start_date,
    end_date,
):
    require_feature(
        vendor=vendor,
        feature_key=(
            FeatureKeys
            .ADVANCED_ANALYTICS
        ),
    )

    return (
        VendorDailyMetric.objects
        .filter(
            vendor=vendor,
            date__range=(
                start_date,
                end_date,
            ),
        )
        .order_by("date")
    )