from django.db.models import Sum, F

from apps.saved_items.models import (
    OfferingAlert,
    SavedOffering,
    SavedStore,
)

from django.db import transaction
from django.utils import timezone

from apps.notifications.services.notification_service import (
    create_notification,
)


def toggle_saved_offering(
    *,
    user,
    offering,
):
    existing = (
        SavedOffering.objects
        .filter(
            user=user,
            offering=offering,
        )
        .first()
    )

    if existing:
        existing.delete()
        return False

    SavedOffering.objects.create(
        user=user,
        offering=offering,
    )

    return True


def toggle_saved_store(
    *,
    user,
    store,
):
    existing = (
        SavedStore.objects
        .filter(
            user=user,
            store=store,
        )
        .first()
    )

    if existing:
        existing.delete()
        return False

    SavedStore.objects.create(
        user=user,
        store=store,
    )

    return True


def create_price_alert(
    *,
    user,
    offering,
    product_variant=None,
    target_price=None,
):
    if product_variant:
        current_price = (
            product_variant.effective_price
        )
    else:
        current_price = (
            offering.base_price
        )

    return OfferingAlert.objects.create(
        user=user,
        offering=offering,
        product_variant=product_variant,
        alert_type=(
            OfferingAlert
            .AlertType
            .PRICE_DROP
        ),
        reference_price=current_price,
        target_price=target_price,
    )


def create_stock_alert(
    *,
    user,
    offering,
    product_variant,
):
    return OfferingAlert.objects.create(
        user=user,
        offering=offering,
        product_variant=product_variant,
        alert_type=(
            OfferingAlert
            .AlertType
            .BACK_IN_STOCK
        ),
    )


def should_trigger_alert(
    alert,
):
    if not alert.is_active:
        return False

    if alert.alert_type == (
        OfferingAlert.AlertType.PRICE_DROP
    ):
        price = (
            alert.product_variant.effective_price
            if alert.product_variant_id
            else alert.offering.base_price
        )

        if price is None:
            return False

        if alert.target_price is not None:
            return price <= alert.target_price

        if alert.reference_price is not None:
            return price < alert.reference_price

        return False

    if not alert.product_variant_id:
        return False

    inventory = (
        alert.product_variant
        .inventory_levels
        .aggregate(
            available=Sum(
                F("quantity_on_hand")
                - F("quantity_reserved")
            )
        )
    )

    return (
        inventory["available"]
        or 0
    ) > 0

@transaction.atomic
def process_offering_alert(
    *,
    alert,
):
    """
    Evaluate and, if appropriate, trigger one
    offering alert.

    Returns True when the alert was triggered.
    """

    alert = (
        OfferingAlert.objects
        .select_for_update()
        .select_related(
            "user",
            "offering",
            "product_variant",
        )
        .get(
            pk=alert.pk
        )
    )

    if not alert.is_active:
        return False

    if not should_trigger_alert(
        alert
    ):
        return False

    if alert.alert_type == (
        OfferingAlert
        .AlertType
        .PRICE_DROP
    ):
        current_price = (
            alert.product_variant
            .effective_price
            if alert.product_variant_id
            else alert.offering.base_price
        )

        title = "Price drop alert"

        body = (
            f"{alert.offering.title} "
            f"is now available for "
            f"R{current_price}."
        )

        event_key = (
            "OFFERING_PRICE_DROP"
        )

    else:
        title = "Back in stock"

        body = (
            f"{alert.offering.title} "
            "is back in stock."
        )

        event_key = (
            "OFFERING_BACK_IN_STOCK"
        )

    create_notification(
        user=alert.user,
        event_key=event_key,
        title=title,
        body=body,
        data={
            "offering_id": str(
                alert.offering_id
            ),
            "product_variant_id": (
                str(
                    alert.product_variant_id
                )
                if alert.product_variant_id
                else None
            ),
            "alert_id": str(
                alert.id
            ),
        },
    )

    alert.last_triggered_at = (
        timezone.now()
    )

    alert.is_active = False

    alert.save(
        update_fields=[
            "last_triggered_at",
            "is_active",
        ]
    )

    return True