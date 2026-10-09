from django.contrib import admin

from .models import (
    Brand,
    Product,
    ProductOption,
    ProductOptionValue,
    ProductVariant,
    ProductVariantMedia,
    VariantOptionValue,
)


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "name",
        "slug",
    )

    prepopulated_fields = {
        "slug": (
            "name",
        ),
    }


class ProductOptionInline(
    admin.TabularInline
):
    model = ProductOption

    extra = 0


class ProductVariantInline(
    admin.TabularInline
):
    model = ProductVariant

    extra = 0

    fields = (
        "title",
        "seller_sku",
        "barcode",
        "price_override",
        "is_active",
    )

    readonly_fields = (
        "title",
    )


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "offering",
        "brand",
        "manufacturer",
        "model_number",
        "condition",
        "requires_shipping",
    )

    list_filter = (
        "condition",
        "requires_shipping",
        "is_fragile",
    )

    search_fields = (
        "offering__title",
        "brand__name",
        "manufacturer",
        "model_number",
    )

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )

    inlines = [
        ProductOptionInline,
        ProductVariantInline,
    ]


@admin.register(ProductOption)
class ProductOptionAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "name",
        "position",
    )

    search_fields = (
        "product__offering__title",
        "name",
    )


@admin.register(ProductOptionValue)
class ProductOptionValueAdmin(
    admin.ModelAdmin
):
    list_display = (
        "option",
        "value",
        "display_value",
        "position",
    )

    search_fields = (
        "option__product__offering__title",
        "option__name",
        "value",
    )


class VariantOptionValueInline(
    admin.TabularInline
):
    model = VariantOptionValue

    extra = 0


class ProductVariantMediaInline(
    admin.TabularInline
):
    model = ProductVariantMedia

    extra = 0


@admin.register(ProductVariant)
class ProductVariantAdmin(
    admin.ModelAdmin
):
    list_display = (
        "product",
        "title",
        "seller_sku",
        "barcode",
        "price_override",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "product__offering__title",
        "seller_sku",
        "barcode",
        "title",
    )

    readonly_fields = (
        "id",
        "combination_key",
        "created_at",
        "updated_at",
    )

    inlines = [
        VariantOptionValueInline,
        ProductVariantMediaInline,
    ]