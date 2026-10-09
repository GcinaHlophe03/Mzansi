from apps.products.models import (
    Product,
    ProductVariant,
)


def get_product_for_offering(
    offering,
):
    return (
        Product.objects
        .select_related(
            "offering",
            "brand",
        )
        .filter(
            offering=offering,
        )
        .first()
    )


def get_product_variants(
    product,
):
    return (
        ProductVariant.objects
        .filter(
            product=product,
        )
        .prefetch_related(
            "option_assignments__option",
            "option_assignments__value",
            "variant_media__media",
        )
    )


def get_active_product_variants(
    product,
):
    return (
        get_product_variants(
            product
        )
        .filter(
            is_active=True,
        )
    )


def get_product_with_configuration(
    product_id,
):
    return (
        Product.objects
        .select_related(
            "offering",
            "offering__store",
            "offering__category",
            "brand",
        )
        .prefetch_related(
            "options__values",
            "variants__option_assignments__value",
        )
        .filter(
            pk=product_id,
        )
        .first()
    )