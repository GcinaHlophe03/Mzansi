import logging
from decimal import Decimal

from django.db import DatabaseError, transaction
from django.db.models import Count, Sum

from apps.analytics.models import (
    AnalyticsEvent,
    VendorDailyMetric,
)
from apps.orders.models import (
    Order,
    OrderItem,
    SellerOrder,
)


ZERO_MONEY = Decimal("0.00")


def record_event(
    *,
    event_type,
    user=None,
    vendor=None,
    store=None,
    offering=None,
    order=None,
    session_id="",
    metadata=None,
):
    """
    Record a marketplace analytics event.

    Analytics events are intentionally lightweight.

    Examples:
    - offering viewed
    - store viewed
    - offering saved
    - item added to cart
    - checkout started
    - purchase completed

    Business operations should not depend on analytics
    events succeeding. Analytics records describe activity;
    they do not drive core marketplace state.
    """

    return AnalyticsEvent.objects.create(
        event_type=event_type,
        user=user,
        vendor=vendor,
        store=store,
        offering=offering,
        order=order,
        session_id=session_id,
        metadata=metadata or {},
    )



def record_directory_event(*, event_type, store, metadata=None):
    try:
        with transaction.atomic():
            record_event(event_type=event_type, store=store, vendor=store.vendor, metadata=metadata)
    except DatabaseError:
        logging.getLogger(__name__).warning("Directory analytics write failed", exc_info=True)


def rebuild_vendor_metrics(
    *,
    vendor,
    date,
):
    """
    Recalculate one vendor's daily analytics row.

    This function rebuilds the daily metric from source
    records rather than incrementing counters blindly.

    That makes the aggregation idempotent:

        rebuild once  -> correct totals
        rebuild again -> same correct totals

    This becomes especially useful once Celery Beat begins
    running analytics aggregation jobs in Stage 32.
    """

    events = AnalyticsEvent.objects.filter(
        vendor=vendor,
        occurred_at__date=date,
    )

    offering_views = events.filter(
        event_type=(
            AnalyticsEvent.EventType.OFFERING_VIEW
        )
    ).count()

    store_views = events.filter(
        event_type=(
            AnalyticsEvent.EventType.STORE_VIEW
        )
    ).count()

    saves = events.filter(
        event_type=(
            AnalyticsEvent.EventType.SAVE_OFFERING
        )
    ).count()

    add_to_carts = events.filter(
        event_type=(
            AnalyticsEvent.EventType.ADD_TO_CART
        )
    ).count()

    paid_seller_orders = SellerOrder.objects.filter(
        vendor=vendor,
        order__placed_at__date=date,
        order__payment_status=(
            Order.PaymentStatus.PAID
        ),
    )

    order_totals = paid_seller_orders.aggregate(
        order_count=Count(
            "id"
        ),
        gross=Sum(
            "total_amount"
        ),
        discount=Sum(
            "discount_amount"
        ),
        commission=Sum(
            "commission_amount"
        ),
        net=Sum(
            "vendor_net_amount"
        ),
    )

    units_result = (
        OrderItem.objects
        .filter(
            seller_order__vendor=vendor,
            seller_order__order__placed_at__date=date,
            seller_order__order__payment_status=(
                Order.PaymentStatus.PAID
            ),
        )
        .aggregate(
            total=Sum(
                "quantity"
            )
        )
    )

    order_count = (
        order_totals[
            "order_count"
        ]
        or 0
    )

    units_sold = (
        units_result[
            "total"
        ]
        or 0
    )

    gross_revenue = (
        order_totals[
            "gross"
        ]
        or ZERO_MONEY
    )

    discounts = (
        order_totals[
            "discount"
        ]
        or ZERO_MONEY
    )

    commission = (
        order_totals[
            "commission"
        ]
        or ZERO_MONEY
    )

    vendor_net_revenue = (
        order_totals[
            "net"
        ]
        or ZERO_MONEY
    )

    metric, _ = (
        VendorDailyMetric.objects
        .update_or_create(
            vendor=vendor,
            date=date,
            defaults={
                "offering_views": (
                    offering_views
                ),
                "store_views": (
                    store_views
                ),
                "saves": saves,
                "add_to_carts": (
                    add_to_carts
                ),
                "orders": (
                    order_count
                ),
                "units_sold": (
                    units_sold
                ),
                "gross_revenue": (
                    gross_revenue
                ),
                "discounts": (
                    discounts
                ),
                "commission": (
                    commission
                ),
                "vendor_net_revenue": (
                    vendor_net_revenue
                ),
            },
        )
    )

    return metric