from django.db import IntegrityError, transaction
from django.utils.text import slugify

from apps.offerings.models import Offering
from apps.products.exceptions import (
    DuplicateVariantCombination,
    InvalidProductOffering,
    InvalidProductOption,
    InvalidVariantCombination,
    ProductAlreadyExists,
    ProductStructureLocked,
)
from apps.products.models import (
    Brand,
    Product,
    ProductOption,
    ProductOptionValue,
    ProductVariant,
    VariantOptionValue,
)


@transaction.atomic
def create_product(
    *,
    offering,
    brand=None,
    manufacturer="",
    model_number="",
    condition=Product.Condition.NEW,
    condition_notes="",
    warranty_months=None,
    country_of_origin="",
    requires_shipping=True,
    is_fragile=False,
    specifications=None,
):
    """
    Attach physical-product behaviour to an existing
    PHYSICAL_PRODUCT Offering.
    """

    offering = (
        Offering.objects
        .select_for_update()
        .get(
            pk=offering.pk,
        )
    )

    if offering.offering_type != (
        Offering
        .OfferingType
        .PHYSICAL_PRODUCT
    ):
        raise InvalidProductOffering(
            "Only PHYSICAL_PRODUCT Offerings may "
            "have a Product record."
        )

    if Product.objects.filter(
        offering=offering,
    ).exists():
        raise ProductAlreadyExists(
            "This Offering already has a Product."
        )

    product = Product(
        offering=offering,
        brand=brand,
        manufacturer=manufacturer,
        model_number=model_number,
        condition=condition,
        condition_notes=condition_notes,
        warranty_months=warranty_months,
        country_of_origin=(
            country_of_origin.upper()
            if country_of_origin
            else ""
        ),
        requires_shipping=requires_shipping,
        is_fragile=is_fragile,
        specifications=specifications or {},
    )

    product.full_clean()

    product.save()

    return product


@transaction.atomic
def create_product_option(
    *,
    product,
    name,
    position=0,
):
    """
    Define an option before Variants exist.

    Once variants exist, product structure is locked
    because adding another required option would make
    existing combinations incomplete.
    """

    product = (
        Product.objects
        .select_for_update()
        .get(
            pk=product.pk,
        )
    )

    if product.variants.exists():
        raise ProductStructureLocked(
            "New options cannot be added after "
            "variants have been created."
        )

    return ProductOption.objects.create(
        product=product,
        name=name.strip(),
        position=position,
    )


def create_product_option_value(
    *,
    option,
    value,
    display_value="",
    metadata=None,
    position=0,
):
    return ProductOptionValue.objects.create(
        option=option,
        value=value.strip(),
        display_value=display_value.strip(),
        metadata=metadata or {},
        position=position,
    )


def _validate_variant_values(
    *,
    product,
    option_values,
):
    """
    Ensure:
      - every value belongs to this Product
      - exactly one value exists for every Product option
    """

    options = list(
        product.options
        .all()
        .order_by(
            "position",
            "name",
        )
    )

    supplied_values = list(
        ProductOptionValue.objects
        .select_related("option")
        .filter(
            id__in=option_values,
        )
    )

    if len(supplied_values) != len(
        set(option_values)
    ):
        raise InvalidVariantCombination(
            "One or more option values are invalid."
        )

    if not options:
        if supplied_values:
            raise InvalidVariantCombination(
                "This Product does not define options."
            )

        return [], "DEFAULT", "Default"

    option_ids = {
        option.id
        for option in options
    }

    supplied_option_ids = {
        value.option_id
        for value in supplied_values
    }

    if supplied_option_ids != option_ids:
        raise InvalidVariantCombination(
            "A Variant must contain exactly one value "
            "for every Product option."
        )

    for value in supplied_values:
        if value.option.product_id != product.id:
            raise InvalidProductOption(
                "An option value belongs to another "
                "Product."
            )

    values_by_option = {
        value.option_id: value
        for value in supplied_values
    }

    ordered_values = [
        values_by_option[option.id]
        for option in options
    ]

    combination_key = "|".join(
        str(value.id)
        for value in ordered_values
    )

    title = " / ".join(
        (
            value.display_value
            or value.value
        )
        for value in ordered_values
    )

    return (
        ordered_values,
        combination_key,
        title,
    )


@transaction.atomic
def create_product_variant(
    *,
    product,
    option_value_ids=None,
    seller_sku="",
    barcode="",
    price_override=None,
    compare_at_price=None,
    cost_price=None,
    weight_grams=None,
    length_mm=None,
    width_mm=None,
    height_mm=None,
):
    """
    Create one purchasable Product configuration.
    """

    product = (
        Product.objects
        .select_for_update()
        .prefetch_related(
            "options__values",
        )
        .get(
            pk=product.pk,
        )
    )

    option_value_ids = (
        option_value_ids
        or []
    )

    (
        option_values,
        combination_key,
        title,
    ) = _validate_variant_values(
        product=product,
        option_values=option_value_ids,
    )

    if ProductVariant.objects.filter(
        product=product,
        combination_key=combination_key,
    ).exists():
        raise DuplicateVariantCombination(
            "This Product already has a Variant "
            "with this option combination."
        )

    variant = ProductVariant(
        product=product,
        title=title,
        seller_sku=seller_sku.strip(),
        barcode=barcode.strip(),
        combination_key=combination_key,
        price_override=price_override,
        compare_at_price=compare_at_price,
        cost_price=cost_price,
        weight_grams=weight_grams,
        length_mm=length_mm,
        width_mm=width_mm,
        height_mm=height_mm,
    )

    variant.full_clean()

    try:
        variant.save()

    except IntegrityError as exc:
        raise DuplicateVariantCombination(
            "This Variant already exists."
        ) from exc

    VariantOptionValue.objects.bulk_create(
        [
            VariantOptionValue(
                variant=variant,
                option=value.option,
                value=value,
            )
            for value in option_values
        ]
    )

    return variant