from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.carts.models import CartItem
from apps.finance.services.ledger_service import (
    release_seller_order_funds,
)
from apps.orders.models import (
    OrderItem,
    SellerOrder,
)
from apps.shipping.models import (
    CartShippingSelection,
    Shipment,
    ShipmentItem,
    ShippingMethod,
    TrackingEvent,
)


def calculate_cart_shipping(
    *,
    cart,
):
    physical_items = (
        cart.items
        .filter(
            item_type=(
                CartItem.ItemType
                .PHYSICAL_PRODUCT
            )
        )
        .select_related(
            "offering__store"
        )
    )

    stores = {}

    for item in physical_items:
        store = item.offering.store

        stores.setdefault(
            store.id,
            {
                "store": store,
                "subtotal": Decimal("0.00"),
            },
        )

        stores[
            store.id
        ]["subtotal"] += (
            item.subtotal
        )

    breakdown = {}

    total = Decimal("0.00")

    for store_id, data in stores.items():
        store = data["store"]
        subtotal = data["subtotal"]

        selection = (
            CartShippingSelection.objects
            .select_related(
                "shipping_method"
            )
            .filter(
                cart=cart,
                store=store,
            )
            .first()
        )

        if selection:
            method = (
                selection.shipping_method
            )
        else:
            method = (
                ShippingMethod.objects
                .filter(
                    store=store,
                    is_active=True,
                )
                .order_by(
                    "-is_default",
                    "flat_rate",
                )
                .first()
            )

        if not method:
            raise ValueError(
                f"No shipping method "
                f"configured for {store}."
            )

        amount = method.flat_rate

        if (
            method.free_shipping_threshold
            is not None
            and subtotal
            >= method.free_shipping_threshold
        ):
            amount = Decimal("0.00")

        breakdown[str(store_id)] = amount

        total += amount

    return {
        "total": total,
        "breakdown": breakdown,
    }


@transaction.atomic
def create_shipment(
    *,
    seller_order,
    shipping_method,
):
    shipment = Shipment.objects.create(
        seller_order=seller_order,
        shipping_method=shipping_method,
        provider=shipping_method.provider,
        shipping_cost=(
            seller_order.shipping_amount
        ),
    )

    physical_items = (
        seller_order.items
        .filter(
            item_type=(
                OrderItem.ItemType
                .PHYSICAL_PRODUCT
            )
        )
    )

    for item in physical_items:
        ShipmentItem.objects.create(
            shipment=shipment,
            order_item=item,
            quantity=item.quantity,
        )

    return shipment


@transaction.atomic
def mark_shipment_shipped(
    *,
    shipment,
    tracking_number="",
):
    shipment = (
        Shipment.objects
        .select_for_update()
        .get(pk=shipment.pk)
    )

    shipment.status = (
        Shipment.Status.SHIPPED
    )

    shipment.tracking_number = (
        tracking_number
    )

    shipment.shipped_at = (
        timezone.now()
    )

    shipment.save()

    shipment.seller_order.status = (
        SellerOrder.Status.SHIPPED
    )

    shipment.seller_order.save(
        update_fields=["status"]
    )

    return shipment


@transaction.atomic
def mark_shipment_delivered(
    *,
    shipment,
):
    shipment = (
        Shipment.objects
        .select_for_update()
        .select_related(
            "seller_order"
        )
        .get(pk=shipment.pk)
    )

    shipment.status = (
        Shipment.Status.DELIVERED
    )

    shipment.delivered_at = (
        timezone.now()
    )

    shipment.save()

    seller_order = (
        shipment.seller_order
    )

    all_delivered = not (
        seller_order.shipments
        .exclude(
            status=(
                Shipment.Status
                .DELIVERED
            )
        )
        .exists()
    )

    if all_delivered:
        seller_order.status = (
            SellerOrder.Status.DELIVERED
        )

        seller_order.save(
            update_fields=["status"]
        )

        release_seller_order_funds(
            seller_order=seller_order
        )

    return shipment