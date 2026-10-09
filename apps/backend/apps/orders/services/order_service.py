import secrets
from decimal import Decimal

from django.db import transaction

from apps.carts.models import (
    Cart,
    CartItem,
)
from apps.digital_goods.models import (
    DigitalProduct,
)
from apps.digital_goods.services.digital_service import (
    grant_entitlement,
)
from apps.bookings.services.booking_service import (
    confirm_booking_hold,
)
from apps.inventory.services.inventory_service import (
    consume_reservation,
)
from apps.orders.models import (
    Order,
    OrderItem,
    SellerOrder,
)
from apps.rentals.services.rental_service import (
    confirm_rental_hold,
)
from apps.subscriptions.selectors.subscription_selectors import (
    get_current_subscription,
)


def _generate_order_number():
    return (
        "MZ-"
        + secrets.token_hex(6).upper()
    )


@transaction.atomic
def create_order_from_cart(
    *,
    cart,
    pricing,
    shipping_breakdown,
    shipping_address_snapshot,
    billing_address_snapshot,
    reservation_map,
):
    order = Order.objects.create(
        order_number=(
            _generate_order_number()
        ),
        customer=cart.user,
        currency=cart.currency,
        subtotal=pricing["subtotal"],
        discount_amount=(
            pricing["discount"]
        ),
        shipping_amount=(
            pricing["shipping"]
        ),
        tax_amount=pricing["tax"],
        total_amount=pricing["total"],
        shipping_address_snapshot=(
            shipping_address_snapshot
        ),
        billing_address_snapshot=(
            billing_address_snapshot
        ),
    )

    stores = {}

    for line in pricing["lines"]:
        item = line["cart_item"]
        store = item.offering.store

        stores.setdefault(
            store.id,
            {
                "store": store,
                "lines": [],
            },
        )

        stores[
            store.id
        ]["lines"].append(line)

    for store_id, group in stores.items():
        store = group["store"]
        vendor = store.vendor

        subscription = (
            get_current_subscription(
                vendor
            )
        )

        commission_rate = (
            subscription.plan.commission_rate
            if subscription
            else Decimal("0.00")
        )

        items_subtotal = sum(
            (
                line["subtotal"]
                for line
                in group["lines"]
            ),
            Decimal("0.00"),
        )

        discount = sum(
            (
                line["discount"]
                for line
                in group["lines"]
            ),
            Decimal("0.00"),
        )

        shipping = (
            shipping_breakdown
            .get(
                str(store_id),
                Decimal("0.00"),
            )
        )

        merchandise_net = (
            items_subtotal
            - discount
        )

        commission = (
            merchandise_net
            * commission_rate
            / Decimal("100")
        ).quantize(
            Decimal("0.01")
        )

        seller_total = (
            merchandise_net
            + shipping
        )

        vendor_net = (
            seller_total
            - commission
        )

        seller_order = (
            SellerOrder.objects.create(
                order=order,
                vendor=vendor,
                store=store,
                items_subtotal=(
                    items_subtotal
                ),
                discount_amount=discount,
                shipping_amount=shipping,
                tax_amount=0,
                commission_rate=(
                    commission_rate
                ),
                commission_amount=(
                    commission
                ),
                vendor_net_amount=(
                    vendor_net
                ),
                total_amount=seller_total,
            )
        )

        for line in group["lines"]:
            cart_item = (
                line["cart_item"]
            )

            sku = ""

            if cart_item.product_variant:
                sku = (
                    cart_item
                    .product_variant
                    .seller_sku
                )

            order_item = (
                OrderItem.objects.create(
                    seller_order=seller_order,
                    offering=(
                        cart_item.offering
                    ),
                    item_type=(
                        cart_item.item_type
                    ),
                    title_snapshot=(
                        cart_item
                        .offering
                        .title
                    ),
                    sku_snapshot=sku,
                    unit_price=(
                        cart_item.unit_price
                    ),
                    quantity=(
                        cart_item.quantity
                    ),
                    subtotal=(
                        line["subtotal"]
                    ),
                    discount_amount=(
                        line["discount"]
                    ),
                    tax_amount=0,
                    total_amount=(
                        line["subtotal"]
                        - line["discount"]
                    ),
                    product_variant=(
                        cart_item
                        .product_variant
                    ),
                    stock_reservation=(
                        reservation_map
                        .get(
                            str(
                                cart_item.id
                            )
                        )
                    ),
                    service_package=(
                        cart_item
                        .service_package
                    ),
                    booking_hold=(
                        cart_item
                        .booking_hold
                    ),
                    rental_hold=(
                        cart_item
                        .rental_hold
                    ),
                    quote=(
                        cart_item.quote
                    ),
                    metadata_snapshot=(
                        cart_item.metadata
                    ),
                )
            )

    cart.status = (
        Cart.Status.CONVERTED
    )

    cart.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    return order


@transaction.atomic
def finalize_paid_order(
    *,
    order,
):
    order = (
        Order.objects
        .select_for_update()
        .get(pk=order.pk)
    )

    if order.payment_status == (
        Order.PaymentStatus.PAID
    ):
        return order

    items = (
        OrderItem.objects
        .filter(
            seller_order__order=order
        )
        .select_related(
            "stock_reservation",
            "booking_hold",
            "rental_hold",
            "offering",
        )
    )

    for item in items:

        if item.stock_reservation_id:
            consume_reservation(
                reservation=(
                    item.stock_reservation
                ),
                reference_type="ORDER",
                reference_id=str(order.id),
            )

        if item.booking_hold_id:
            booking = (
                confirm_booking_hold(
                    hold=item.booking_hold
                )
            )

            item.booking = booking
            item.save(
                update_fields=[
                    "booking"
                ]
            )

        if item.rental_hold_id:
            reservation = (
                confirm_rental_hold(
                    hold=item.rental_hold
                )
            )

            item.rental_reservation = (
                reservation
            )

            item.save(
                update_fields=[
                    "rental_reservation"
                ]
            )

        if item.item_type == (
            OrderItem.ItemType
            .DIGITAL_PRODUCT
        ):
            digital_product = (
                DigitalProduct.objects
                .get(
                    offering=item.offering
                )
            )

            entitlement, _ = (
                grant_entitlement(
                    digital_product=(
                        digital_product
                    ),
                    customer=(
                        order.customer
                    ),
                    source_reference=(
                        f"order-item:"
                        f"{item.id}"
                    ),
                )
            )

            item.digital_entitlement = (
                entitlement
            )

            item.save(
                update_fields=[
                    "digital_entitlement"
                ]
            )

    order.payment_status = (
        Order.PaymentStatus.PAID
    )

    order.status = (
        Order.Status.CONFIRMED
    )

    order.save()

    order.seller_orders.update(
        status=(
            SellerOrder.Status.CONFIRMED
        )
    )

    return order