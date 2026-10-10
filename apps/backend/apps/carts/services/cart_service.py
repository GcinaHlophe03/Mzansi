from django.db import transaction
from django.utils import timezone

from apps.bookings.models import BookingHold
from apps.carts.models import Cart, CartItem
from apps.digital_goods.models import DigitalProduct
from apps.inventory.exceptions import InsufficientStock
from apps.inventory.selectors.inventory_selectors import (
    find_inventory_level,
)
from apps.products.models import ProductVariant
from apps.quotes.models import Quote
from apps.rentals.models import RentalHold
from apps.service_offerings.models import (
    Service,
    ServicePackage,
)


def get_or_create_active_cart(
    *,
    user,
):
    cart, _ = Cart.objects.get_or_create(
        user=user,
        status=Cart.Status.ACTIVE,
        defaults={
            "currency": "ZAR",
        },
    )

    return cart


@transaction.atomic
def add_physical_product(
    *,
    cart,
    variant,
    quantity=1,
):
    variant = (
        ProductVariant.objects
        .select_related(
            "product__offering"
        )
        .get(pk=variant.pk)
    )

    inventory_level = find_inventory_level(
        variant=variant,
        quantity=quantity,
    )

    if not inventory_level:
        raise InsufficientStock(
            "No inventory location has enough stock."
        )

    existing = (
        CartItem.objects
        .select_for_update()
        .filter(
            cart=cart,
            item_type=(
                CartItem.ItemType
                .PHYSICAL_PRODUCT
            ),
            product_variant=variant,
        )
        .first()
    )

    if existing:
        new_quantity = (
            existing.quantity
            + quantity
        )

        inventory_level = find_inventory_level(
            variant=variant,
            quantity=new_quantity,
        )

        if not inventory_level:
            raise InsufficientStock(
                "Not enough stock for requested quantity."
            )

        existing.quantity = new_quantity
        existing.inventory_level = (
            inventory_level
        )
        existing.unit_price = (
            variant.effective_price
        )

        existing.save()

        return existing

    return CartItem.objects.create(
        cart=cart,
        item_type=(
            CartItem.ItemType
            .PHYSICAL_PRODUCT
        ),
        offering=variant.product.offering,
        product_variant=variant,
        inventory_level=inventory_level,
        quantity=quantity,
        unit_price=variant.effective_price,
        currency=(
            variant.product
            .offering
            .currency
        ),
    )


def add_service(
    *,
    cart,
    service,
    package=None,
):
    price = (
        package.price
        if package
        else (
            service.offering.base_price
            or 0
        )
    )

    return CartItem.objects.create(
        cart=cart,
        item_type=CartItem.ItemType.SERVICE,
        offering=service.offering,
        service_package=package,
        quantity=1,
        unit_price=price,
        currency=service.offering.currency,
    )


def add_booking_hold(
    *,
    cart,
    hold,
):
    if (
        hold.status
        != BookingHold.Status.ACTIVE
        or hold.expires_at
        <= timezone.now()
    ):
        raise ValueError(
            "Booking hold is no longer valid."
        )

    return CartItem.objects.create(
        cart=cart,
        item_type=CartItem.ItemType.BOOKING,
        offering=(
            hold.bookable_service
            .service
            .offering
        ),
        booking_hold=hold,
        quantity=1,
        unit_price=hold.quoted_price,
        currency=(
            hold.bookable_service
            .service
            .offering
            .currency
        ),
    )


def add_rental_hold(
    *,
    cart,
    hold,
):
    if (
        hold.status
        != RentalHold.Status.ACTIVE
        or hold.expires_at
        <= timezone.now()
    ):
        raise ValueError(
            "Rental hold is no longer valid."
        )

    return CartItem.objects.create(
        cart=cart,
        item_type=CartItem.ItemType.RENTAL,
        offering=hold.rental.offering,
        rental_hold=hold,
        quantity=1,
        unit_price=hold.rental_amount,
        currency=hold.rental.offering.currency,
    )


def add_digital_product(
    *,
    cart,
    digital_product,
):
    return CartItem.objects.create(
        cart=cart,
        item_type=(
            CartItem.ItemType
            .DIGITAL_PRODUCT
        ),
        offering=digital_product.offering,
        quantity=1,
        unit_price=(
            digital_product
            .offering
            .base_price
            or 0
        ),
        currency=(
            digital_product
            .offering
            .currency
        ),
    )


def add_quote(
    *,
    cart,
    quote,
):
    if quote.status != Quote.Status.ACCEPTED:
        raise ValueError(
            "Only accepted quotes may be added."
        )

    return CartItem.objects.create(
        cart=cart,
        item_type=CartItem.ItemType.QUOTE,
        offering=(
            quote.quote_request
            .service
            .offering
        ),
        quote=quote,
        quantity=1,
        unit_price=quote.total_amount,
        currency=quote.currency,
    )

@transaction.atomic
def set_cart_item_quantity(
    *,
    cart,
    item,
    quantity,
):
    if quantity < 1:
        raise ValueError(
            "Quantity must be at least 1."
        )

    item = (
        CartItem.objects
        .select_for_update()
        .select_related(
            "product_variant"
        )
        .get(
            pk=item.pk,
            cart=cart,
        )
    )

    if item.item_type != (
        CartItem.ItemType
        .PHYSICAL_PRODUCT
    ):
        if quantity != 1:
            raise ValueError(
                "This item type must "
                "have quantity 1."
            )

    else:
        inventory_level = (
            find_inventory_level(
                variant=(
                    item.product_variant
                ),
                quantity=quantity,
            )
        )

        if not inventory_level:
            raise InsufficientStock(
                "Not enough stock."
            )

        item.inventory_level = (
            inventory_level
        )

    item.quantity = quantity

    item.save(
        update_fields=[
            "quantity",
            "inventory_level",
            "updated_at",
        ]
    )

    return item


@transaction.atomic
def remove_cart_item(
    *,
    cart,
    item,
):
    item = (
        CartItem.objects
        .select_for_update()
        .get(
            pk=item.pk,
            cart=cart,
        )
    )

    item.delete()