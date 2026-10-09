def get_active_vendor_membership(
    *,
    user,
    vendor,
):
    return (
        VendorMembership.objects
        .filter(
            user=user,
            vendor=vendor,
            status=VendorMembership.Status.ACTIVE,
        )
        .first()
    )


def user_has_vendor_role(
    *,
    user,
    vendor,
    roles,
):
    return VendorMembership.objects.filter(
        user=user,
        vendor=vendor,
        status=VendorMembership.Status.ACTIVE,
        role__in=roles,
    ).exists()