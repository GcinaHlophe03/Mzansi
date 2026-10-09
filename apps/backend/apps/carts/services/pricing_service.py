from decimal import Decimal

from django.utils import timezone

from apps.bookings.models import BookingHold
from apps.carts.models import CartItem
from apps.quotes.models import Quote
from apps.rentals.models import RentalHold


def refresh_cart_prices(
    *,
    cart,
):
    subtotal = Decimal("0.00")

    lines = []

    items = (
        cart.items
        .select_related(
            "offering",
            "product_variant__product__offering",
            "service_package",
            "booking_hold",
            "rental_hold",
            "quote",
        )
        .all()
    )

    for item in items:

        if item.item_type == (
            CartItem.ItemType
            .PHYSICAL_PRODUCT
        ):
            current_price = (
                item.product_variant
                .effective_price
            )

        elif item.item_type == (
            CartItem.ItemType.SERVICE
        ):
            if item.service_package:
                current_price = (
                    item.service_package.price
                )
            else:
                current_price = (
                    item.offering.base_price
                    or Decimal("0.00")
                )

        elif item.item_type == (
            CartItem.ItemType.BOOKING
        ):
            hold = item.booking_hold

            if (
                hold.status
                != BookingHold.Status.ACTIVE
                or hold.expires_at
                <= timezone.now()
            ):
                raise ValueError(
                    "Booking hold expired."
                )

            current_price = (
                hold.quoted_price
            )

        elif item.item_type == (
            CartItem.ItemType.RENTAL
        ):
            hold = item.rental_hold

            if (
                hold.status
                != RentalHold.Status.ACTIVE
                or hold.expires_at
                <= timezone.now()
            ):
                raise ValueError(
                    "Rental hold expired."
                )

            current_price = (
                hold.rental_amount
            )

        elif item.item_type == (
            CartItem.ItemType.QUOTE
        ):
            if item.quote.status != (
                Quote.Status.ACCEPTED
            ):
                raise ValueError(
                    "Quote is no longer valid."
                )

            current_price = (
                item.quote.total_amount
            )

        else:
            current_price = (
                item.offering.base_price
                or Decimal("0.00")
            )

        item.unit_price = current_price

        item.save(
            update_fields=[
                "unit_price",
                "updated_at",
            ]
        )

        line_subtotal = (
            current_price
            * item.quantity
        )

        subtotal += line_subtotal

        lines.append(
            {
                "cart_item": item,
                "cart_item_id": item.id,
                "store": item.offering.store,
                "subtotal": line_subtotal,
                "discount": Decimal("0.00"),
            }
        )

    return {
        "subtotal": subtotal,
        "discount": Decimal("0.00"),
        "shipping": Decimal("0.00"),
        "tax": Decimal("0.00"),
        "total": subtotal,
        "lines": lines,
    }