from rest_framework.permissions import (
    BasePermission,
)

from apps.vendors.models import (
    VendorMembership,
)


SELLER_MANAGEMENT_ROLES = {
    "OWNER",
    "ADMIN",
    "MANAGER",
}

CATALOG_MANAGEMENT_ROLES = {
    "OWNER",
    "ADMIN",
    "MANAGER",
    "CATALOG_MANAGER",
}

INVENTORY_MANAGEMENT_ROLES = {
    "OWNER",
    "ADMIN",
    "MANAGER",
    "INVENTORY_MANAGER",
}

ORDER_MANAGEMENT_ROLES = {
    "OWNER",
    "ADMIN",
    "MANAGER",
    "ORDER_MANAGER",
}

FINANCE_ROLES = {
    "OWNER",
    "ADMIN",
    "MANAGER",
    "FINANCE",
}


def active_vendor_memberships(
    user,
):
    if (
        not user
        or not user.is_authenticated
    ):
        return (
            VendorMembership.objects.none()
        )

    return (
        VendorMembership.objects
        .filter(
            user=user,
            status="ACTIVE",
        )
    )


def accessible_vendor_ids(
    user,
):
    return (
        active_vendor_memberships(user)
        .values_list(
            "vendor_id",
            flat=True,
        )
    )


def user_has_vendor_role(
    *,
    user,
    vendor_id,
    roles=None,
):
    queryset = (
        active_vendor_memberships(user)
        .filter(
            vendor_id=vendor_id
        )
    )

    if roles:
        queryset = queryset.filter(
            role__in=roles
        )

    return queryset.exists()


def resolve_vendor_id(
    obj,
):
    if hasattr(
        obj,
        "vendor_id",
    ):
        return obj.vendor_id

    if hasattr(
        obj,
        "vendor",
    ) and obj.vendor:
        return obj.vendor.id

    if hasattr(
        obj,
        "store",
    ) and obj.store:
        return obj.store.vendor_id

    if hasattr(
        obj,
        "offering",
    ) and obj.offering:
        return (
            obj.offering
            .store
            .vendor_id
        )

    if hasattr(
        obj,
        "seller_order",
    ) and obj.seller_order:
        return (
            obj.seller_order
            .vendor_id
        )

    if hasattr(
        obj,
        "location",
    ) and obj.location:
        return obj.location.vendor_id

    return None


class IsVendorMember(
    BasePermission
):
    def has_permission(
        self,
        request,
        view,
    ):
        return (
            request.user
            and request.user.is_authenticated
        )

    def has_object_permission(
        self,
        request,
        view,
        obj,
    ):
        vendor_id = resolve_vendor_id(
            obj
        )

        if vendor_id is None:
            return False

        return user_has_vendor_role(
            user=request.user,
            vendor_id=vendor_id,
        )