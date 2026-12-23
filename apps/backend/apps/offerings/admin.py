from django import forms
from django.contrib import admin, messages
from django.core.files.uploadedfile import UploadedFile
from django.shortcuts import redirect

from apps.common.files.validators import validate_public_media_kind
from apps.offerings.storage import OfferingStorageUnavailable
from apps.stores.photo_storage import prepare_directory_photo

from .models import (
    Offering,
    OfferingMedia,
)


class OfferingMediaForm(forms.ModelForm):
    class Meta:
        model = OfferingMedia
        fields = "__all__"

    def clean(self):
        cleaned = super().clean()
        file = cleaned.get("file")
        media_type = cleaned.get("media_type")
        if isinstance(file, UploadedFile) and media_type:
            try:
                validate_public_media_kind(file=file, media_type=media_type)
                if media_type == OfferingMedia.MediaType.IMAGE:
                    prepare_directory_photo(file)
            except forms.ValidationError as exc:
                self.add_error("file", exc)
        return cleaned


class OfferingMediaAdminMixin:
    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except OfferingStorageUnavailable:
            self.message_user(
                request,
                "Media storage is unavailable. No changes were saved. Try again or save without the attachment.",
                messages.ERROR,
            )
            return redirect(request.path)


class OfferingMediaInline(
    admin.TabularInline
):
    model = OfferingMedia
    form = OfferingMediaForm

    extra = 0


@admin.register(Offering)
class OfferingAdmin(OfferingMediaAdminMixin, admin.ModelAdmin):
    prepopulated_fields = {"slug": ("title",)}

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
class OfferingMediaAdmin(OfferingMediaAdminMixin, admin.ModelAdmin):
    form = OfferingMediaForm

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