from django.db import transaction
from django.utils import timezone

from apps.vendors.models import (
    Vendor,
    VendorMembership,
)

from apps.subscriptions.services.subscription_service import (
    assign_default_subscription,
)


@transaction.atomic
def create_vendor(
    *,
    owner,
    legal_name,
    trading_name="",
    business_type=Vendor.BusinessType.SOLE_PROPRIETOR,
    registration_number=None,
    support_email="",
    support_phone="",
):
    """
    Create a vendor and make the creator an OWNER.

    This operation is atomic:

    either both the Vendor and owner membership are
    created, or neither is created.
    """

    vendor = Vendor.objects.create(
        legal_name=legal_name,
        trading_name=trading_name,
        business_type=business_type,
        registration_number=registration_number,
        support_email=support_email,
        support_phone=support_phone,
        created_by=owner,
    )

    VendorMembership.objects.create(
    vendor=vendor,
    user=owner,
    role=VendorMembership.Role.OWNER,
    status=VendorMembership.Status.ACTIVE,
    joined_at=timezone.now(),
)

    assign_default_subscription(
    vendor=vendor,
)

    return vendor