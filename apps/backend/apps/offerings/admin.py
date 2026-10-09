from django.contrib import admin

from .models import (
    Offering,
    OfferingMedia,
)


class OfferingMediaInline(
    admin.TabularInline
):
    model = OfferingMedia

    extra = 0


@admin.register(Offering)
class OfferingAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "store",
        "offering_type",
        "category",
        "pricing_type",
        "base_price",
        "currency",
        "status",
        "moderation_status",
        "created_at",
    )

    list_filter = (
        "offering_type",
        "pricing_type",
        "status",
        "moderation_status",
        "currency",
    )

    search_fields = (
        "title",
        "slug",
        "store__name",
        "store__vendor__legal_name",
    )

    readonly_fields = (
        "id",
        "published_at",
        "archived_at",
        "created_at",
        "updated_at",
    )

    inlines = [
        OfferingMediaInline,
    ]


@admin.register(OfferingMedia)
class OfferingMediaAdmin(
    admin.ModelAdmin
):
    list_display = (
        "offering",
        "media_type",
        "is_primary",
        "sort_order",
        "created_at",
    )

    list_filter = (
        "media_type",
        "is_primary",
    )

    search_fields = (
        "offering__title",
        "alt_text",
    )