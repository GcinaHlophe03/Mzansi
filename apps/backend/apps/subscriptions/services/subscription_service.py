from django.db import transaction
from django.utils import timezone

from apps.subscriptions.exceptions import (
    DefaultPlanNotConfigured,
)
from apps.subscriptions.models import (
    SubscriptionEvent,
    SubscriptionPlan,
    VendorSubscription,
)
from apps.vendors.models import Vendor


def get_default_plan():
    plan = (
        SubscriptionPlan.objects
        .filter(
            is_default=True,
            is_active=True,
        )
        .first()
    )

    if not plan:
        raise DefaultPlanNotConfigured(
            "No active default subscription plan "
            "has been configured."
        )

    return plan


@transaction.atomic
def assign_default_subscription(
    *,
    vendor,
):
    """
    Ensure that a Vendor has a current subscription.

    Safe to call more than once.
    """

    vendor = (
        Vendor.objects
        .select_for_update()
        .get(
            pk=vendor.pk,
        )
    )

    current = (
        VendorSubscription.objects
        .select_related("plan")
        .filter(
            vendor=vendor,
            is_current=True,
        )
        .first()
    )

    if current:
        return current

    plan = get_default_plan()

    subscription = (
        VendorSubscription.objects.create(
            vendor=vendor,
            plan=plan,
            status=(
                VendorSubscription.Status.ACTIVE
            ),
            billing_interval=(
                VendorSubscription
                .BillingInterval.NONE
            ),
            is_current=True,
        )
    )

    SubscriptionEvent.objects.create(
        subscription=subscription,
        event_type=(
            SubscriptionEvent.EventType.CREATED
        ),
        metadata={
            "plan_code": plan.code,
        },
    )

    return subscription


@transaction.atomic
def change_subscription(
    *,
    vendor,
    new_plan,
    billing_interval,
    actor=None,
    replace_current=False,
):
    """
    Replace a vendor's current subscription while
    retaining the previous subscription as history.
    """

    if not new_plan.is_active:
        raise ValueError(
            "Cannot switch to an inactive plan."
        )

    vendor = (
        Vendor.objects
        .select_for_update()
        .get(
            pk=vendor.pk,
        )
    )

    current = (
        VendorSubscription.objects
        .select_related("plan")
        .filter(
            vendor=vendor,
            is_current=True,
        )
        .first()
    )

    if (
        current
        and not replace_current
        and current.plan_id == new_plan.id
        and current.billing_interval
        == billing_interval
    ):
        return current

    previous_plan_code = None

    if current:
        previous_plan_code = (
            current.plan.code
        )

        current.is_current = False

        current.status = (
            VendorSubscription
            .Status.SUPERSEDED
        )

        current.ended_at = timezone.now()

        current.save(
            update_fields=[
                "is_current",
                "status",
                "ended_at",
                "updated_at",
            ]
        )

    subscription = (
        VendorSubscription.objects.create(
            vendor=vendor,
            plan=new_plan,
            status=(
                VendorSubscription.Status.ACTIVE
            ),
            billing_interval=billing_interval,
            is_current=True,
        )
    )

    SubscriptionEvent.objects.create(
        subscription=subscription,
        event_type=(
            SubscriptionEvent
            .EventType.PLAN_CHANGED
        ),
        actor=actor,
        metadata={
            "previous_plan": previous_plan_code,
            "new_plan": new_plan.code,
        },
    )

    return subscription