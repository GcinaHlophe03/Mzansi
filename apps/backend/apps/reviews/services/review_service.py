from decimal import Decimal

from django.db import transaction
from django.db.models import Avg, Count, Q

from apps.bookings.models import Booking
from apps.orders.models import (
    Order,
    OrderItem,
    SellerOrder,
)
from apps.rentals.models import RentalReservation
from apps.reviews.exceptions import (
    ReviewAlreadyExists,
    ReviewNotAllowed,
    ReviewReplyNotAllowed,
)
from apps.reviews.models import (
    OfferingRatingSummary,
    Review,
    ReviewReply,
)
from apps.vendors.models import VendorMembership
from apps.vendors.selectors.vendor_selectors import (
    user_has_vendor_role,
)


def can_review_order_item(
    *,
    user,
    order_item,
):
    order = order_item.seller_order.order

    if order.customer_id != user.id:
        return False

    if order.payment_status != (
        Order.PaymentStatus.PAID
    ):
        return False

    if order_item.item_type == (
        OrderItem.ItemType.PHYSICAL_PRODUCT
    ):
        return order_item.seller_order.status in {
            SellerOrder.Status.DELIVERED,
            SellerOrder.Status.COMPLETED,
        }

    if order_item.item_type == (
        OrderItem.ItemType.BOOKING
    ):
        return (
            order_item.booking_id
            and order_item.booking.status
            == Booking.Status.COMPLETED
        )

    if order_item.item_type == (
        OrderItem.ItemType.RENTAL
    ):
        return (
            order_item.rental_reservation_id
            and order_item
            .rental_reservation
            .status
            == RentalReservation.Status.COMPLETED
        )

    if order_item.item_type == (
        OrderItem.ItemType.DIGITAL_PRODUCT
    ):
        return (
            order_item.digital_entitlement_id
            is not None
        )

    return order_item.seller_order.status == (
        SellerOrder.Status.COMPLETED
    )


@transaction.atomic
def create_review(
    *,
    user,
    order_item,
    rating,
    title="",
    body="",
):
    order_item = (
        OrderItem.objects
        .select_related(
            "seller_order__order",
            "offering",
            "booking",
            "rental_reservation",
        )
        .get(pk=order_item.pk)
    )

    if hasattr(order_item, "review"):
        raise ReviewAlreadyExists(
            "This transaction has already been reviewed."
        )

    if not can_review_order_item(
        user=user,
        order_item=order_item,
    ):
        raise ReviewNotAllowed(
            "This transaction is not eligible for review."
        )

    if rating < 1 or rating > 5:
        raise ValueError(
            "Rating must be between 1 and 5."
        )

    review = Review.objects.create(
        order_item=order_item,
        offering=order_item.offering,
        reviewer=user,
        rating=rating,
        title=title,
        body=body,
    )

    rebuild_rating_summary(
        offering=order_item.offering,
    )

    return review


def rebuild_rating_summary(
    *,
    offering,
):
    published = Review.objects.filter(
        offering=offering,
        status=Review.Status.PUBLISHED,
    )

    stats = published.aggregate(
        average=Avg("rating"),
        count=Count("id"),
    )

    summary, _ = (
        OfferingRatingSummary.objects
        .get_or_create(
            offering=offering
        )
    )

    summary.average_rating = (
        stats["average"]
        or Decimal("0.00")
    )

    summary.review_count = (
        stats["count"]
        or 0
    )

    for rating in range(1, 6):
        setattr(
            summary,
            f"rating_{rating}_count",
            published.filter(
                rating=rating
            ).count(),
        )

    summary.save()

    return summary


@transaction.atomic
def reply_to_review(
    *,
    review,
    user,
    body,
):
    store = review.directory_store if review.directory_store_id else review.offering.store
    vendor = store.vendor

    allowed = user_has_vendor_role(
        user=user,
        vendor=vendor,
        roles=[
            VendorMembership.Role.OWNER,
            VendorMembership.Role.ADMIN,
            VendorMembership.Role.MANAGER,
            VendorMembership.Role.SUPPORT,
        ],
    )

    if not allowed:
        raise ReviewReplyNotAllowed(
            "User cannot reply on behalf of this vendor."
        )

    reply, _ = (
        ReviewReply.objects
        .update_or_create(
            review=review,
            defaults={
                "author": user,
                "body": body,
            },
        )
    )

    return reply