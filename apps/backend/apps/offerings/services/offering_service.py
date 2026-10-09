from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.offerings.exceptions import (
    InvalidOfferingCategory,
    InvalidOfferingTransition,
    OfferingPublicationBlocked,
)
from apps.offerings.models import Offering
from apps.offerings.services.offering_entitlements import (
    OFFERING_ENTITLEMENTS,
)
from apps.stores.models import Store
from apps.subscriptions.services.entitlement_service import (
    require_feature,
    require_within_limit,
)
from apps.vendors.models import Vendor


def _generate_unique_slug(
    *,
    store,
    title,
):
    base_slug = slugify(title)

    if not base_slug:
        base_slug = "offering"

    slug = base_slug

    counter = 2

    while Offering.objects.filter(
        store=store,
        slug=slug,
    ).exists():
        slug = (
            f"{base_slug}-{counter}"
        )

        counter += 1

    return slug


@transaction.atomic
def create_offering(
    *,
    store,
    category,
    offering_type,
    created_by,
    title,
    description="",
    short_description="",
    pricing_type=Offering.PricingType.FIXED,
    base_price=None,
    currency="ZAR",
):
    """
    Create a draft Offering while enforcing the
    Vendor's subscription feature and usage limit.
    """

    store = (
        Store.objects
        .select_related("vendor")
        .get(
            pk=store.pk,
        )
    )

    vendor = (
        Vendor.objects
        .select_for_update()
        .get(
            pk=store.vendor_id,
        )
    )

    if not category.is_active:
        raise InvalidOfferingCategory(
            "Offerings cannot be created in an "
            "inactive category."
        )

    entitlement = (
        OFFERING_ENTITLEMENTS[
            offering_type
        ]
    )

    require_feature(
        vendor=vendor,
        feature_key=(
            entitlement["feature"]
        ),
    )

    current_usage = (
        Offering.objects
        .filter(
            store__vendor=vendor,
            offering_type=offering_type,
        )
        .exclude(
            status=Offering.Status.ARCHIVED,
        )
        .count()
    )

    require_within_limit(
        vendor=vendor,
        limit_key=(
            entitlement["limit"]
        ),
        current_usage=current_usage,
        requested_increment=1,
    )

    slug = _generate_unique_slug(
        store=store,
        title=title,
    )

    return Offering.objects.create(
        store=store,
        category=category,
        offering_type=offering_type,
        title=title,
        slug=slug,
        short_description=short_description,
        description=description,
        pricing_type=pricing_type,
        base_price=base_price,
        currency=currency,
        created_by=created_by,
    )


@transaction.atomic
def publish_offering(
    *,
    offering,
):
    """
    Publish an Offering.

    Vendor and Store must both be allowed to transact.
    """

    offering = (
        Offering.objects
        .select_for_update()
        .select_related(
            "store",
            "store__vendor",
            "category",
        )
        .get(
            pk=offering.pk,
        )
    )

    vendor = offering.store.vendor

    if vendor.status != (
        Vendor.Status.ACTIVE
    ):
        raise OfferingPublicationBlocked(
            "Vendor is not active."
        )

    if vendor.verification_status != (
        Vendor.VerificationStatus.VERIFIED
    ):
        raise OfferingPublicationBlocked(
            "Vendor has not completed verification."
        )

    if offering.store.status != (
        Store.Status.ACTIVE
    ):
        raise OfferingPublicationBlocked(
            "Store is not active."
        )

    if not offering.category.is_active:
        raise OfferingPublicationBlocked(
            "Offering category is not active."
        )

    if offering.moderation_status in {
        Offering.ModerationStatus.PENDING,
        Offering.ModerationStatus.REJECTED,
        Offering.ModerationStatus.FLAGGED,
    }:
        raise OfferingPublicationBlocked(
            "Offering cannot currently be published "
            "because of its moderation status."
        )

    if offering.status == (
        Offering.Status.ARCHIVED
    ):
        raise InvalidOfferingTransition(
            "An archived Offering cannot be "
            "published directly."
        )

    offering.status = (
        Offering.Status.ACTIVE
    )

    if not offering.published_at:
        offering.published_at = (
            timezone.now()
        )

    offering.save(
        update_fields=[
            "status",
            "published_at",
            "updated_at",
        ]
    )

    return offering


@transaction.atomic
def pause_offering(
    *,
    offering,
):
    offering = (
        Offering.objects
        .select_for_update()
        .get(
            pk=offering.pk,
        )
    )

    if offering.status != (
        Offering.Status.ACTIVE
    ):
        raise InvalidOfferingTransition(
            "Only active Offerings can be paused."
        )

    offering.status = (
        Offering.Status.PAUSED
    )

    offering.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    return offering


@transaction.atomic
def archive_offering(
    *,
    offering,
):
    offering = (
        Offering.objects
        .select_for_update()
        .get(
            pk=offering.pk,
        )
    )

    if offering.status == (
        Offering.Status.ARCHIVED
    ):
        return offering

    offering.status = (
        Offering.Status.ARCHIVED
    )

    offering.archived_at = (
        timezone.now()
    )

    offering.save(
        update_fields=[
            "status",
            "archived_at",
            "updated_at",
        ]
    )

    return offering