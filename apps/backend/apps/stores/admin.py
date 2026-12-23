from django import forms
from django.contrib import admin
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from .photo_storage import prepare_directory_photo

from .models import (
    DirectoryListing,
    Store,
    StoreOperatingHour,
)


class DirectoryPhotoAdminForm(forms.ModelForm):
    def clean(self):
        cleaned = super().clean()
        for field in ("logo", "banner", "image"):
            upload = cleaned.get(field)
            if isinstance(upload, UploadedFile):
                try:
                    prepare_directory_photo(upload)
                except forms.ValidationError as exc:
                    self.add_error(field, exc)
        return cleaned


class StoreOperatingHourInline(
    admin.TabularInline
):
    model = StoreOperatingHour

    extra = 0


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    form = DirectoryPhotoAdminForm
    list_display = (
        "name",
        "vendor",
        "status",
        "directory_submitted_at",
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
        "directory_submitted_at",
    )

    fieldsets = (
        ("Directory listing", {
            "fields": ("vendor", "name", "slug", "category", "directory_type", "short_description", "description"),
        }),
        ("Photos", {"fields": ("logo", "banner")}),
        ("Public contact and location", {
            "fields": ("city", "province", "website_url", "support_email", "support_phone", "whatsapp_number"),
        }),
        ("Publication and policies", {
            "fields": ("status", "is_primary", "return_policy", "shipping_policy", "service_policy"),
        }),
        ("Record", {"fields": ("id", "created_by", "created_at", "updated_at", "published_at", "directory_submitted_at")}),
    )

    def save_model(self, request, obj, form, change):
        previous = Store.objects.filter(pk=obj.pk).only("logo", "banner").first() if change else None
        super().save_model(request, obj, form, change)
        if previous:
            for field in ("logo", "banner"):
                old = getattr(previous, field)
                if old and old.name != getattr(obj, field).name:
                    transaction.on_commit(
                        lambda storage=old.storage, name=old.name: storage.delete(name),
                        robust=True,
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

@admin.register(DirectoryListing)
class DirectoryListingAdmin(admin.ModelAdmin):
    form = DirectoryPhotoAdminForm
    list_display = ("name", "store", "listing_type", "price", "is_visible")
    list_filter = ("listing_type", "is_visible")
    search_fields = ("name", "store__name")
