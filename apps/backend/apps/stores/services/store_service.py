from django.db import transaction
from django.utils.text import slugify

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
    Create a Store while enforcing the vendor's
    subscription limit.
    """

    # Lock this vendor while counting/creating stores
    # to prevent simultaneous requests from bypassing
    # the subscription limit.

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