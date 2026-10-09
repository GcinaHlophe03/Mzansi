from apps.subscriptions.exceptions import (
    FeatureNotAvailable,
    PlanLimitExceeded,
    PlanLimitNotConfigured,
)
from apps.subscriptions.models import (
    PlanFeature,
)
from apps.subscriptions.selectors.subscription_selectors import (
    get_current_subscription,
    get_plan_limit,
)
from apps.subscriptions.services.subscription_service import (
    assign_default_subscription,
)


def _get_subscription(vendor):
    subscription = (
        get_current_subscription(
            vendor
        )
    )

    if not subscription:
        subscription = (
            assign_default_subscription(
                vendor=vendor,
            )
        )

    return subscription


def has_feature(
    *,
    vendor,
    feature_key,
):
    subscription = (
        _get_subscription(
            vendor
        )
    )

    return PlanFeature.objects.filter(
        plan=subscription.plan,
        feature__key=feature_key,
        feature__is_active=True,
        enabled=True,
    ).exists()


def require_feature(
    *,
    vendor,
    feature_key,
):
    if not has_feature(
        vendor=vendor,
        feature_key=feature_key,
    ):
        raise FeatureNotAvailable(
            feature_key,
        )


def get_limit_value(
    *,
    vendor,
    limit_key,
):
    """
    Return:

        integer → finite limit

        None    → unlimited
    """

    subscription = (
        _get_subscription(
            vendor
        )
    )

    plan_limit = get_plan_limit(
        plan=subscription.plan,
        limit_key=limit_key,
    )

    if plan_limit is None:
        raise PlanLimitNotConfigured(
            f"Limit '{limit_key}' is not configured "
            f"for plan '{subscription.plan.code}'."
        )

    return plan_limit.value


def require_within_limit(
    *,
    vendor,
    limit_key,
    current_usage,
    requested_increment=1,
):
    limit = get_limit_value(
        vendor=vendor,
        limit_key=limit_key,
    )

    # NULL means unlimited.
    if limit is None:
        return

    projected_usage = (
        current_usage
        + requested_increment
    )

    if projected_usage > limit:
        raise PlanLimitExceeded(
            limit_key=limit_key,
            limit=limit,
            current_usage=current_usage,
            requested_increment=(
                requested_increment
            ),
        )