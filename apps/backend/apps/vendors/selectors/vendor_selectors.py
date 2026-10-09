from apps.vendors.models import (
    Vendor,
    VendorMembership,
)


def get_user_vendors(user):
    """
    Return all Vendors where the supplied user has an
    active membership.
    """

    return (
        Vendor.objects
        .filter(
            memberships__user=user,
            memberships__status=(
                VendorMembership.Status.ACTIVE
            ),
        )
        .distinct()
    )


def get_vendor_members(vendor):
    """
    Return all active memberships belonging to a Vendor.
    """

    return (
        VendorMembership.objects
        .filter(
            vendor=vendor,
            status=(
                VendorMembership.Status.ACTIVE
            ),
        )
        .select_related("user")
    )


def user_has_vendor_access(
    *,
    user,
    vendor,
):
    """
    Return True if the user has any active membership
    with the Vendor.
    """

    return VendorMembership.objects.filter(
        user=user,
        vendor=vendor,
        status=(
            VendorMembership.Status.ACTIVE
        ),
    ).exists()


def get_active_vendor_membership(
    *,
    user,
    vendor,
):
    """
    Return the user's active membership with the Vendor,
    or None if they do not have one.
    """

    return (
        VendorMembership.objects
        .filter(
            user=user,
            vendor=vendor,
            status=(
                VendorMembership.Status.ACTIVE
            ),
        )
        .first()
    )


def user_has_vendor_role(
    *,
    user,
    vendor,
    roles,
):
    """
    Return True if the user has an active membership
    with the Vendor and their role is one of the
    supplied roles.

    Example:

        user_has_vendor_role(
            user=user,
            vendor=vendor,
            roles=[
                VendorMembership.Role.OWNER,
                VendorMembership.Role.ADMIN,
            ],
        )
    """

    return VendorMembership.objects.filter(
        user=user,
        vendor=vendor,
        status=(
            VendorMembership.Status.ACTIVE
        ),
        role__in=roles,
    ).exists()