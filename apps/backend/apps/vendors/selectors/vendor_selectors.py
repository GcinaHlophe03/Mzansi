from apps.vendors.models import (
    Vendor,
    VendorMembership,
)


def get_user_vendors(user):
    """
    Return vendors where the user currently has
    an active membership.
    """

    return Vendor.objects.filter(
        memberships__user=user,
        memberships__status=(
            VendorMembership.Status.ACTIVE
        ),
    ).distinct()


def get_vendor_members(vendor):
    """
    Return active vendor memberships.
    """

    return (
        VendorMembership.objects
        .filter(
            vendor=vendor,
            status=VendorMembership.Status.ACTIVE,
        )
        .select_related("user")
    )


def user_has_vendor_access(
    *,
    user,
    vendor,
):
    return VendorMembership.objects.filter(
        user=user,
        vendor=vendor,
        status=VendorMembership.Status.ACTIVE,
    ).exists()