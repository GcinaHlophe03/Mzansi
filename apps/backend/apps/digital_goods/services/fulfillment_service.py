from django.db import transaction

from apps.digital_goods.models import (
    DigitalEntitlement,
    DigitalProduct,
)
from apps.digital_goods.services.digital_service import (
    grant_entitlement,
)
from apps.orders.models import (
    Order,
    OrderItem,
)


@transaction.atomic
def grant_paid_order_entitlements(
    *,
    order,
):
    """
    Grant digital entitlements for every digital
    OrderItem in a successfully paid order.

    Safe to execute repeatedly for the same order.
    """

    order = (
        Order.objects
        .select_for_update()
        .select_related(
            "customer",
        )
        .get(
            pk=order.pk
        )
    )

    # Important:
    # Do NOT select_related("digital_entitlement")
    # here because that FK is nullable. PostgreSQL
    # cannot apply FOR UPDATE to the nullable side
    # of the resulting OUTER JOIN.
    items = (
        OrderItem.objects
        .select_for_update()
        .select_related(
            "offering",
        )
        .filter(
            seller_order__order=order,
            item_type=(
                OrderItem
                .ItemType
                .DIGITAL_PRODUCT
            ),
        )
    )

    entitlements = []

    for item in items:
        if item.digital_entitlement_id:
            entitlement = (
                DigitalEntitlement.objects
                .get(
                    pk=(
                        item
                        .digital_entitlement_id
                    )
                )
            )

            entitlements.append(
                entitlement
            )

            continue

        digital_product = (
            DigitalProduct.objects
            .filter(
                offering_id=(
                    item.offering_id
                )
            )
            .first()
        )

        if digital_product is None:
            raise ValueError(
                (
                    "Digital order item "
                    f"{item.id} has no "
                    "DigitalProduct."
                )
            )

        source_reference = (
            f"ORDER_ITEM:{item.id}"
        )

        entitlement = (
            DigitalEntitlement.objects
            .filter(
                source_reference=(
                    source_reference
                )
            )
            .first()
        )

        if entitlement is not None:
            if (
                entitlement.customer_id
                != order.customer_id
            ):
                raise ValueError(
                    (
                        "Existing digital "
                        "entitlement belongs "
                        "to another customer."
                    )
                )

            if (
                entitlement
                .digital_product_id
                != digital_product.id
            ):
                raise ValueError(
                    (
                        "Existing digital "
                        "entitlement belongs "
                        "to another product."
                    )
                )

        else:
            entitlement, _ = (
                grant_entitlement(
                    digital_product=(
                        digital_product
                    ),
                    customer=(
                        order.customer
                    ),
                    source_reference=(
                        source_reference
                    ),
                    issue_license=False,
                )
            )

        item.digital_entitlement = (
            entitlement
        )

        item.save(
            update_fields=[
                "digital_entitlement",
            ]
        )

        entitlements.append(
            entitlement
        )

        if order.payment_status != (
    Order.PaymentStatus.PAID
):
         raise ValueError(
        (
            "Digital entitlements can only "
            "be granted for paid orders."
        )
    ) 

    return entitlements