from apps.subscriptions.models import (
    PlanLimit,
    VendorSubscription,
)


def get_current_subscription(vendor):
    return (
        VendorSubscription.objects
        .select_related("plan")
        .filter(
            vendor=vendor,
            is_current=True,
        )
        .first()
    )


def get_subscription_history(vendor):
    return (
        VendorSubscription.objects
        .select_related("plan")
        .filter(
            vendor=vendor,
        )
        .order_by(
            "-created_at",
        )
    )


def get_plan_limit(
    *,
    plan,
    limit_key,
):
    return (
        PlanLimit.objects
        .select_related("limit")
        .filter(
            plan=plan,
            limit__key=limit_key,
            limit__is_active=True,
        )
        .first()
    )