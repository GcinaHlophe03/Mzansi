from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.stores.exceptions import (
    StorePublicationBlocked,
)
from apps.stores.models import Store
from apps.subscriptions.constants import (
    LimitKeys,
)
from apps.subscriptions.services.entitlement_service import (
    require_within_limit,
)
from apps.vendors.models import Vendor


@transaction.atomic
def create_store(
    *,
    vendor,
    created_by,
    name,
    description="",
    support_email="",
    support_phone="",
    is_primary=False,
):
    """
    Create a Store while enforcing the Vendor's
    subscription limits.
    """

    vendor = (
        Vendor.objects
        .select_for_update()
        .get(
            pk=vendor.pk,
        )
    )

    current_store_count = (
        vendor.stores
        .exclude(
            status=Store.Status.ARCHIVED,
        )
        .count()
    )

    require_within_limit(
        vendor=vendor,
        limit_key=LimitKeys.MAX_STORES,
        current_usage=current_store_count,
        requested_increment=1,
    )

    base_slug = slugify(name)

    slug = base_slug

    counter = 2

    while Store.objects.filter(
        slug=slug,
    ).exists():
        slug = (
            f"{base_slug}-{counter}"
        )

        counter += 1

    if not vendor.stores.exists():
        is_primary = True

    return Store.objects.create(
        vendor=vendor,
        name=name,
        slug=slug,
        description=description,
        support_email=support_email,
        support_phone=support_phone,
        is_primary=is_primary,
        created_by=created_by,
    )


@transaction.atomic
def activate_store(
    *,
    store,
):
    """
    Publish and activate a marketplace Store.

    A Store may only become active when its owning
    Vendor is active and verified.
    """

    store = (
        Store.objects
        .select_for_update()
        .select_related(
            "vendor"
        )
        .get(
            pk=store.pk,
        )
    )

    vendor = store.vendor

    if vendor.status != (
        Vendor.Status.ACTIVE
    ):
        raise StorePublicationBlocked(
            "Vendor is not active."
        )

    if vendor.verification_status != (
        Vendor.VerificationStatus.VERIFIED
    ):
        raise StorePublicationBlocked(
            "Vendor has not completed verification."
        )

    store.status = (
        Store.Status.ACTIVE
    )

    if not store.published_at:
        store.published_at = (
            timezone.now()
        )

    store.save(
        update_fields=[
            "status",
            "published_at",
            "updated_at",
        ]
    )

    return store