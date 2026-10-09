import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.offerings.models import (
    Offering,
    OfferingMedia,
)


class Brand(models.Model):
    """
    Reusable product brand.

    Examples:
        Samsung
        Apple
        Nike
        Sony
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    name = models.CharField(
        max_length=150,
        unique=True,
    )

    slug = models.SlugField(
        max_length=180,
        unique=True,
    )

    description = models.TextField(
        blank=True,
    )

    website_url = models.URLField(
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "products_brand"

        ordering = [
            "name",
        ]

    def __str__(self):
        return self.name


class Product(models.Model):
    """
    Physical-product-specific data attached to an
    Offering.

    The Offering remains the marketplace listing.
    """

    class Condition(models.TextChoices):
        NEW = (
            "NEW",
            "New",
        )

        USED_LIKE_NEW = (
            "USED_LIKE_NEW",
            "Used - Like New",
        )

        USED_GOOD = (
            "USED_GOOD",
            "Used - Good",
        )

        USED_FAIR = (
            "USED_FAIR",
            "Used - Fair",
        )

        REFURBISHED = (
            "REFURBISHED",
            "Refurbished",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    offering = models.OneToOneField(
        Offering,
        on_delete=models.CASCADE,
        related_name="product",
    )

    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        related_name="products",
        null=True,
        blank=True,
    )

    manufacturer = models.CharField(
        max_length=255,
        blank=True,
    )

    model_number = models.CharField(
        max_length=150,
        blank=True,
    )

    condition = models.CharField(
        max_length=30,
        choices=Condition.choices,
        default=Condition.NEW,
    )

    condition_notes = models.TextField(
        blank=True,
    )

    warranty_months = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    country_of_origin = models.CharField(
        max_length=2,
        blank=True,
    )

    requires_shipping = models.BooleanField(
        default=True,
    )

    is_fragile = models.BooleanField(
        default=False,
    )

    specifications = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "products_product"

    def clean(self):
        super().clean()

        if (
            self.offering_id
            and self.offering.offering_type
            != Offering.OfferingType.PHYSICAL_PRODUCT
        ):
            raise ValidationError(
                {
                    "offering": (
                        "A Product may only belong to "
                        "a PHYSICAL_PRODUCT Offering."
                    )
                }
            )

    def __str__(self):
        return self.offering.title


class ProductOption(models.Model):
    """
    Configurable dimension of a Product.

    Examples:
        Colour
        Size
        Storage
        Material
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="options",
    )

    name = models.CharField(
        max_length=100,
    )

    position = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "products_option"

        ordering = [
            "position",
            "name",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "product",
                    "name",
                ],
                name="unique_product_option_name",
            ),
        ]

    def __str__(self):
        return (
            f"{self.product} - "
            f"{self.name}"
        )


class ProductOptionValue(models.Model):
    """
    Value available for a ProductOption.

    Examples:

        Colour -> Black
        Colour -> White

        Size -> Small
        Size -> Medium
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    option = models.ForeignKey(
        ProductOption,
        on_delete=models.CASCADE,
        related_name="values",
    )

    value = models.CharField(
        max_length=100,
    )

    display_value = models.CharField(
        max_length=150,
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    position = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "products_option_value"

        ordering = [
            "position",
            "value",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "option",
                    "value",
                ],
                name="unique_product_option_value",
            ),
        ]

    def __str__(self):
        return (
            f"{self.option.name}: "
            f"{self.value}"
        )


class ProductVariant(models.Model):
    """
    A purchasable configuration of a Product.

    Inventory in Stage 10 will attach to this model.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="variants",
    )

    title = models.CharField(
        max_length=255,
        blank=True,
    )

    seller_sku = models.CharField(
        max_length=100,
        blank=True,
    )

    barcode = models.CharField(
        max_length=100,
        blank=True,
    )

    combination_key = models.CharField(
        max_length=1000,
    )

    price_override = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    compare_at_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    cost_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )

    weight_grams = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    length_mm = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    width_mm = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    height_mm = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "products_variant"

        ordering = [
            "created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "product",
                    "combination_key",
                ],
                name="unique_product_variant_combination",
            ),

            models.UniqueConstraint(
                fields=[
                    "product",
                    "seller_sku",
                ],
                condition=~Q(
                    seller_sku="",
                ),
                name="unique_product_seller_sku",
            ),

            models.CheckConstraint(
                condition=(
                    Q(price_override__isnull=True)
                    | Q(price_override__gte=0)
                ),
                name="variant_price_non_negative",
            ),

            models.CheckConstraint(
                condition=(
                    Q(compare_at_price__isnull=True)
                    | Q(compare_at_price__gte=0)
                ),
                name="variant_compare_price_non_negative",
            ),

            models.CheckConstraint(
                condition=(
                    Q(cost_price__isnull=True)
                    | Q(cost_price__gte=0)
                ),
                name="variant_cost_non_negative",
            ),
        ]

    @property
    def effective_price(self):
        if self.price_override is not None:
            return self.price_override

        if self.product.offering.base_price is not None:
            return self.product.offering.base_price

        return Decimal("0.00")

    def __str__(self):
        if self.title:
            return (
                f"{self.product} - "
                f"{self.title}"
            )

        return str(self.product)


class VariantOptionValue(models.Model):
    """
    Assigns exactly one value for an option to a Variant.

    Example:

        Variant:
            Black / 256GB

        Assignments:
            Colour -> Black
            Storage -> 256GB
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="option_assignments",
    )

    option = models.ForeignKey(
        ProductOption,
        on_delete=models.CASCADE,
        related_name="variant_assignments",
    )

    value = models.ForeignKey(
        ProductOptionValue,
        on_delete=models.CASCADE,
        related_name="variant_assignments",
    )

    class Meta:
        db_table = "products_variant_option_value"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "variant",
                    "option",
                ],
                name="unique_variant_option",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.value_id
            and self.option_id
            and self.value.option_id
            != self.option_id
        ):
            raise ValidationError(
                {
                    "value": (
                        "The selected value does not "
                        "belong to this option."
                    )
                }
            )

        if (
            self.variant_id
            and self.option_id
            and self.option.product_id
            != self.variant.product_id
        ):
            raise ValidationError(
                {
                    "option": (
                        "The selected option does not "
                        "belong to this Product."
                    )
                }
            )

    def __str__(self):
        return (
            f"{self.variant}: "
            f"{self.option.name}="
            f"{self.value.value}"
        )


class ProductVariantMedia(models.Model):
    """
    Associates existing Offering media with a specific
    product variant.

    Example:
        Black variant -> black phone images
        Silver variant -> silver phone images
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="variant_media",
    )

    media = models.ForeignKey(
        OfferingMedia,
        on_delete=models.CASCADE,
        related_name="product_variants",
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    class Meta:
        db_table = "products_variant_media"

        ordering = [
            "sort_order",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "variant",
                    "media",
                ],
                name="unique_variant_media",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.variant_id
            and self.media_id
            and self.media.offering_id
            != self.variant.product.offering_id
        ):
            raise ValidationError(
                {
                    "media": (
                        "Variant media must belong "
                        "to the same Offering."
                    )
                }
            )

    def __str__(self):
        return (
            f"{self.variant} - "
            f"{self.media}"
        )