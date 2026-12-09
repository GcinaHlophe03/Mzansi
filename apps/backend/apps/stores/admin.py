from django.contrib import admin

from .models import (
    Store,
    StoreOperatingHour,
)


class StoreOperatingHourInline(
    admin.TabularInline
):
    model = StoreOperatingHour

    extra = 0


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "vendor",
        "status",
        "is_primary",
        "created_at",
    )

    list_filter = (
        "status",
        "is_primary",
    )

    search_fields = (
        "name",
        "slug",
        "vendor__legal_name",
        "vendor__trading_name",
    )

    prepopulated_fields = {
        "slug": (
            "name",
        ),
    }

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
        "published_at",
    )

    fieldsets = (
        ("Directory listing", {
            "fields": ("vendor", "name", "slug", "category", "short_description", "description"),
        }),
        ("Photos", {"fields": ("logo", "banner")}),
        ("Public contact and location", {
            "fields": ("city", "province", "website_url", "support_email", "support_phone"),
        }),
        ("Publication and policies", {
            "fields": ("status", "is_primary", "return_policy", "shipping_policy", "service_policy"),
        }),
        ("Record", {"fields": ("id", "created_by", "created_at", "updated_at", "published_at")}),
    )

    inlines = [
        StoreOperatingHourInline,
    ]


@admin.register(StoreOperatingHour)
class StoreOperatingHourAdmin(
    admin.ModelAdmin
):
    list_display = (
        "store",
        "weekday",
        "opens_at",
        "closes_at",
        "is_closed",
    )

    list_filter = (
        "weekday",
        "is_closed",
    )