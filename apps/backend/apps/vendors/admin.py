from django.contrib import admin

from .models import (
    Vendor,
    VendorMembership,
)


class VendorMembershipInline(
    admin.TabularInline
):
    model = VendorMembership

    extra = 0

    fields = (
        "user",
        "role",
        "status",
        "joined_at",
    )


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = (
        "legal_name",
        "trading_name",
        "business_type",
        "status",
        "verification_status",
        "created_at",
    )

    list_filter = (
        "business_type",
        "status",
        "verification_status",
    )

    search_fields = (
        "legal_name",
        "trading_name",
        "registration_number",
        "support_email",
    )

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
        "verified_at",
    )

    inlines = [
        VendorMembershipInline,
    ]


@admin.register(VendorMembership)
class VendorMembershipAdmin(
    admin.ModelAdmin
):
    list_display = (
        "user",
        "vendor",
        "role",
        "status",
        "joined_at",
    )

    list_filter = (
        "role",
        "status",
    )

    search_fields = (
        "user__email",
        "vendor__legal_name",
        "vendor__trading_name",
    )

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )