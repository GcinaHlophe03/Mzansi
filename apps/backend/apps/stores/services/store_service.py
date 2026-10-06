from django.db import transaction
from django.utils.text import slugify

from apps.stores.models import Store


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
    Create a Store for a Vendor.

    Subscription limits will be enforced here later.
    """

    base_slug = slugify(name)

    slug = base_slug
    counter = 2

    while Store.objects.filter(
        slug=slug,
    ).exists():
        slug = f"{base_slug}-{counter}"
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