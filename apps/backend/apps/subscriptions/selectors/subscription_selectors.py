from django.conf import settings
from django.db.models import OuterRef, Q
from django.utils import timezone

from apps.subscriptions.models import (
    PlanLimit,
    VendorSubscription,
)


def get_current_subscription(vendor):
    return (
        VendorSubscription.objects
        .select_related("plan", "payfastmandate")
        .filter(
            vendor=vendor,
            is_current=True,
        )
        .first()
    )


def subscription_in_other_payfast_mode(subscription):
    mandate = getattr(subscription, "payfastmandate", None)
    return mandate is not None and not mandate.eft_reference and mandate.sandbox != settings.PAYFAST_SANDBOX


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


def current_feature_assignments(feature_key, vendor_ref):
    return VendorSubscription.objects.filter(
        vendor_id=OuterRef(vendor_ref), is_current=True,
        plan__plan_features__feature__key=feature_key,
        plan__plan_features__feature__is_active=True,
        plan__plan_features__enabled=True,
    ).filter(Q(payfastmandate__isnull=True) | Q(payfastmandate__eft_reference__isnull=False) | Q(payfastmandate__sandbox=settings.PAYFAST_SANDBOX)).filter(
        Q(provider_subscription_reference="") | Q(current_period_end__gt=timezone.now()),
    )
