from decimal import Decimal

from django.utils import timezone

from apps.promotions.models import (
    Coupon,
    Promotion,
)


def _promotion_is_active(
    promotion,
):
    now = timezone.now()

    if not promotion.is_active:
        return False

    if promotion.starts_at > now:
        return False

    if (
        promotion.ends_at
        and promotion.ends_at <= now
    ):
        return False

    if (
        promotion.usage_limit is not None
        and promotion.redemptions.count()
        >= promotion.usage_limit
    ):
        return False

    return True


def _eligible_lines(
    *,
    promotion,
    lines,
):
    store_ids = set(
        promotion.stores.values_list(
            "id",
            flat=True,
        )
    )

    category_ids = set(
        promotion.categories.values_list(
            "id",
            flat=True,
        )
    )

    offering_ids = set(
        promotion.offerings.values_list(
            "id",
            flat=True,
        )
    )

    unrestricted = not (
        store_ids
        or category_ids
        or offering_ids
    )

    eligible = []

    for line in lines:
        item = line["cart_item"]

        if unrestricted:
            eligible.append(line)
            continue

        if item.offering.store_id in store_ids:
            eligible.append(line)
            continue

        if (
            item.offering.category_id
            in category_ids
        ):
            eligible.append(line)
            continue

        if item.offering_id in offering_ids:
            eligible.append(line)

    return eligible


def calculate_promotion(
    *,
    promotion,
    lines,
):
    if not _promotion_is_active(
        promotion
    ):
        return None

    eligible = _eligible_lines(
        promotion=promotion,
        lines=lines,
    )

    eligible_subtotal = sum(
        (
            line["subtotal"]
            for line in eligible
        ),
        Decimal("0.00"),
    )

    if (
        eligible_subtotal
        < promotion.minimum_subtotal
    ):
        return None

    if promotion.discount_type == (
        Promotion.DiscountType
        .FREE_SHIPPING
    ):
        return {
            "promotion": promotion,
            "discount": Decimal("0.00"),
            "free_shipping": True,
            "line_discounts": {},
        }

    if promotion.discount_type == (
        Promotion.DiscountType
        .PERCENTAGE
    ):
        discount = (
            eligible_subtotal
            * promotion.value
            / Decimal("100")
        )

    else:
        discount = min(
            promotion.value,
            eligible_subtotal,
        )

    if (
        promotion.maximum_discount
        is not None
    ):
        discount = min(
            discount,
            promotion.maximum_discount,
        )

    allocations = {}

    if (
        discount > 0
        and eligible_subtotal > 0
    ):
        remaining = discount

        for index, line in enumerate(
            eligible
        ):
            if index == len(eligible) - 1:
                line_discount = remaining
            else:
                ratio = (
                    line["subtotal"]
                    / eligible_subtotal
                )

                line_discount = (
                    discount * ratio
                ).quantize(
                    Decimal("0.01")
                )

                remaining -= line_discount

            allocations[
                str(line["cart_item_id"])
            ] = line_discount

    return {
        "promotion": promotion,
        "discount": discount,
        "free_shipping": False,
        "line_discounts": allocations,
    }


def price_with_promotions(
    *,
    user,
    pricing,
    coupon_code=None,
):
    candidates = []

    if coupon_code:
        coupon = (
            Coupon.objects
            .select_related("promotion")
            .filter(
                code=(
                    coupon_code
                    .strip()
                    .upper()
                ),
                is_active=True,
            )
            .first()
        )

        if not coupon:
            raise ValueError(
                "Invalid coupon code."
            )

        candidates = [
            (
                coupon.promotion,
                coupon,
            )
        ]

    else:
        candidates = [
            (promotion, None)
            for promotion in (
                Promotion.objects
                .filter(
                    is_automatic=True,
                    is_active=True,
                )
            )
        ]

    best = None
    best_coupon = None

    for promotion, coupon in candidates:
        result = calculate_promotion(
            promotion=promotion,
            lines=pricing["lines"],
        )

        if result is None:
            continue

        if (
            promotion.per_customer_limit
            is not None
            and promotion.redemptions.filter(
                user=user
            ).count()
            >= promotion.per_customer_limit
        ):
            continue

        score = (
            pricing["shipping"]
            if result["free_shipping"]
            else result["discount"]
        )

        if (
            best is None
            or score
            > (
                pricing["shipping"]
                if best["free_shipping"]
                else best["discount"]
            )
        ):
            best = result
            best_coupon = coupon

    if best is None:
        return {
            **pricing,
            "promotion": None,
            "coupon": None,
            "free_shipping": False,
        }

    for line in pricing["lines"]:
        line["discount"] = (
            best["line_discounts"]
            .get(
                str(
                    line[
                        "cart_item_id"
                    ]
                ),
                Decimal("0.00"),
            )
        )

    total = (
        pricing["subtotal"]
        - best["discount"]
        + pricing["shipping"]
        + pricing["tax"]
    )

    return {
        **pricing,
        "discount": best["discount"],
        "total": total,
        "promotion": best["promotion"],
        "coupon": best_coupon,
        "free_shipping": (
            best["free_shipping"]
        ),
    }