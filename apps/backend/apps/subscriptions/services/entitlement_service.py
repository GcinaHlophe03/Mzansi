from django.utils import timezone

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
    subscription_in_other_payfast_mode,
)
from apps.subscriptions.services.subscription_service import (
    assign_default_subscription,
    get_default_plan,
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


def _entitlement_plan(vendor):
    subscription = _get_subscription(vendor)
    if subscription_in_other_payfast_mode(subscription):
        return get_default_plan()
    if subscription.provider_subscription_reference and subscription.current_period_end:
        if subscription.current_period_end <= timezone.now():
            return get_default_plan()
    return subscription.plan


def has_feature(
    *,
    vendor,
    feature_key,
):
    return PlanFeature.objects.filter(
        plan=_entitlement_plan(vendor),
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

    plan = _entitlement_plan(vendor)
    plan_limit = get_plan_limit(
        plan=plan,
        limit_key=limit_key,
    )

    if plan_limit is None:
        raise PlanLimitNotConfigured(
            f"Limit '{limit_key}' is not configured "
            f"for plan '{plan.code}'."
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