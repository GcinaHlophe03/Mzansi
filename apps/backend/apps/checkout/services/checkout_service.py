from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.carts.models import (
    Cart,
    CartItem,
)
from apps.carts.services.pricing_service import (
    refresh_cart_prices,
)
from apps.checkout.models import (
    CheckoutSession,
)
from apps.inventory.services.inventory_service import (
    reserve_stock,
)
from apps.orders.services.order_service import (
    create_order_from_cart,
)
from apps.payments.services.payment_service import (
    create_payment,
    get_gateway,
)
from apps.promotions.services.promotion_service import (
    price_with_promotions,
)
from apps.shipping.services.shipping_service import (
    calculate_cart_shipping,
)


def _serializable_pricing(
    pricing,
):
    return {
        "subtotal": str(
            pricing["subtotal"]
        ),
        "discount": str(
            pricing["discount"]
        ),
        "shipping": str(
            pricing["shipping"]
        ),
        "tax": str(
            pricing["tax"]
        ),
        "total": str(
            pricing["total"]
        ),
    }


@transaction.atomic
def begin_checkout(
    *,
    cart,
    idempotency_key,
    shipping_address_snapshot,
    billing_address_snapshot,
    coupon_code="",
    payment_provider="FAKE",
):
    get_gateway(payment_provider)

    # Serialize checkout starts for this buyer, including requests using
    # different carts after a previous cart has been closed.
    get_user_model().objects.select_for_update().only("pk").get(pk=cart.user_id)
    existing = CheckoutSession.objects.filter(
        user_id=cart.user_id,
        idempotency_key=idempotency_key,
    ).first()
    if existing:
        if (
            existing.shipping_address_snapshot != shipping_address_snapshot
            or existing.billing_address_snapshot != billing_address_snapshot
            or existing.coupon_code != coupon_code
            or existing.payment_provider != payment_provider
        ):
            raise ValueError("This idempotency key was used for a different checkout request.")
        return existing

    cart = (
        Cart.objects
        .select_for_update()
        .get(pk=cart.pk)
    )

    if cart.status != (
        Cart.Status.ACTIVE
    ):
        raise ValueError(
            "Cart is not active."
        )

    if CheckoutSession.objects.filter(
        cart=cart,
        status=CheckoutSession.Status.AWAITING_PAYMENT,
        payment_provider__in=["PAYFAST", "PAYSTACK"],
    ).exists():
        raise ValueError("This cart already has a payment awaiting confirmation.")

    if not cart.items.exists():
        raise ValueError(
            "Cannot checkout an empty cart."
        )

    session = (
        CheckoutSession.objects.create(
            cart=cart,
            user=cart.user,
            idempotency_key=(
                idempotency_key
            ),
            coupon_code=coupon_code,
            payment_provider=payment_provider,
            shipping_address_snapshot=(
                shipping_address_snapshot
            ),
            billing_address_snapshot=(
                billing_address_snapshot
            ),
            status=(
                CheckoutSession
                .Status
                .RESERVING
            ),
            expires_at=(
                timezone.now()
                + timedelta(minutes=30)
            ),
        )
    )

    pricing = refresh_cart_prices(
        cart=cart
    )

    shipping = calculate_cart_shipping(
        cart=cart
    )

    pricing["shipping"] = (
        shipping["total"]
    )

    pricing["total"] = (
        pricing["subtotal"]
        + pricing["shipping"]
        + pricing["tax"]
    )

    pricing = price_with_promotions(
        user=cart.user,
        pricing=pricing,
        coupon_code=(
            coupon_code or None
        ),
    )

    if pricing.get(
        "free_shipping"
    ):
        pricing["shipping"] = (
            Decimal("0.00")
        )

        pricing["total"] = (
            pricing["subtotal"]
            - pricing["discount"]
            + pricing["tax"]
        )

        shipping["breakdown"] = {
            key: Decimal("0.00")
            for key
            in shipping["breakdown"]
        }

    reservation_map = {}

    items = (
        cart.items
        .select_related(
            "inventory_level",
        )
        .all()
    )

    for item in items:
        if item.item_type != (
            CartItem.ItemType
            .PHYSICAL_PRODUCT
        ):
            continue

        reservation = reserve_stock(
            inventory_level=(
                item.inventory_level
            ),
            quantity=item.quantity,
            actor=cart.user,
            reference_type=(
                "CHECKOUT"
            ),
            reference_id=str(
                session.id
            ),
            expires_in_minutes=30,
        )

        reservation_map[
            str(item.id)
        ] = reservation

    order = create_order_from_cart(
        cart=cart,
        pricing=pricing,
        shipping_breakdown=(
            shipping["breakdown"]
        ),
        shipping_address_snapshot=(
            shipping_address_snapshot
        ),
        billing_address_snapshot=(
            billing_address_snapshot
        ),
        reservation_map=(
            reservation_map
        ),
    )

    payment = create_payment(
        order=order,
        provider=payment_provider,
    )

    session.order = order

    session.pricing_snapshot = (
        _serializable_pricing(
            pricing
        )
    )

    session.status = (
        CheckoutSession
        .Status
        .AWAITING_PAYMENT
    )

    session.save()

    return session