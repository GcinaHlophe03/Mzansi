from apps.offerings.models import Offering


def get_public_offerings():
    """
    Marketplace-visible Offerings only.
    """

    return (
        Offering.objects
        .filter(
            status=Offering.Status.ACTIVE,
            store__status="ACTIVE",
            store__vendor__status="ACTIVE",
            store__vendor__verification_status="VERIFIED",
            category__is_active=True,
        )
        .select_related(
            "store",
            "store__vendor",
            "category",
        )
        .prefetch_related(
            "media",
        )
    )


def get_store_offerings(
    store,
):
    return (
        Offering.objects
        .filter(
            store=store,
        )
        .select_related(
            "category",
        )
        .prefetch_related(
            "media",
        )
    )


def get_vendor_offerings(
    vendor,
):
    return (
        Offering.objects
        .filter(
            store__vendor=vendor,
        )
        .select_related(
            "store",
            "category",
        )
    )


def get_public_offering(
    *,
    store_slug,
    offering_slug,
):
    return (
        get_public_offerings()
        .filter(
            store__slug=store_slug,
            slug=offering_slug,
        )
        .first()
    )