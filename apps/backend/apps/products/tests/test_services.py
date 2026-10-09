from django.test import TestCase

from apps.accounts.models import User
from apps.catalog.models import Category
from apps.offerings.models import Offering
from apps.offerings.services.offering_service import (
    create_offering,
)
from apps.products.exceptions import (
    DuplicateVariantCombination,
    InvalidProductOffering,
    ProductStructureLocked,
)
from apps.products.models import (
    Product,
)
from apps.products.services.product_service import (
    create_product,
    create_product_option,
    create_product_option_value,
    create_product_variant,
)
from apps.stores.services.store_service import (
    create_store,
)
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class ProductServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = create_vendor(
            owner=self.user,
            legal_name="Test Vendor",
        )

        self.store = create_store(
            vendor=self.vendor,
            created_by=self.user,
            name="Test Store",
        )

        self.category = Category.objects.create(
            name="Phones",
            slug="phones",
        )

        self.offering = create_offering(
            store=self.store,
            category=self.category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.user,
            title="Galaxy S26",
            base_price=19999,
        )

    def test_create_product(
        self,
    ):
        product = create_product(
            offering=self.offering,
            manufacturer="Samsung",
            model_number="S26",
        )

        self.assertEqual(
            product.offering,
            self.offering,
        )

        self.assertEqual(
            product.condition,
            Product.Condition.NEW,
        )

    def test_service_offering_cannot_be_product(
        self,
    ):
        service_offering = create_offering(
            store=self.store,
            category=self.category,
            offering_type=(
                Offering
                .OfferingType
                .SERVICE
            ),
            created_by=self.user,
            title="Phone Repair",
            base_price=500,
        )

        with self.assertRaises(
            InvalidProductOffering
        ):
            create_product(
                offering=service_offering,
            )

    def test_create_variant_with_options(
        self,
    ):
        product = create_product(
            offering=self.offering,
        )

        colour = create_product_option(
            product=product,
            name="Colour",
            position=1,
        )

        storage = create_product_option(
            product=product,
            name="Storage",
            position=2,
        )

        black = create_product_option_value(
            option=colour,
            value="Black",
        )

        storage_256 = (
            create_product_option_value(
                option=storage,
                value="256GB",
            )
        )

        variant = create_product_variant(
            product=product,
            option_value_ids=[
                black.id,
                storage_256.id,
            ],
            seller_sku="S26-BLK-256",
            price_override=19999,
        )

        self.assertEqual(
            variant.title,
            "Black / 256GB",
        )

        self.assertEqual(
            variant.seller_sku,
            "S26-BLK-256",
        )

        self.assertEqual(
            variant.option_assignments.count(),
            2,
        )


    def test_duplicate_variant_combination_rejected(
        self,
    ):
        product = create_product(
            offering=self.offering,
        )

        colour = create_product_option(
            product=product,
            name="Colour",
        )

        black = create_product_option_value(
            option=colour,
            value="Black",
        )

        create_product_variant(
            product=product,
            option_value_ids=[
                black.id,
            ],
        )

        with self.assertRaises(
            DuplicateVariantCombination
        ):
            create_product_variant(
                product=product,
                option_value_ids=[
                    black.id,
                ],
            )


    def test_options_locked_after_variant_created(
        self,
    ):
        product = create_product(
            offering=self.offering,
        )

        create_product_variant(
            product=product,
        )

        with self.assertRaises(
            ProductStructureLocked
        ):
            create_product_option(
                product=product,
                name="Colour",
            )


    def test_product_without_options_gets_default_variant(
        self,
    ):
        product = create_product(
            offering=self.offering,
        )

        variant = create_product_variant(
            product=product,
            seller_sku="USB-001",
        )

        self.assertEqual(
            variant.title,
            "Default",
        )

        self.assertEqual(
            variant.combination_key,
            "DEFAULT",
        )


    def test_variant_inherits_offering_price(
        self,
    ):
        product = create_product(
            offering=self.offering,
        )

        variant = create_product_variant(
            product=product,
        )

        self.assertEqual(
            variant.effective_price,
            self.offering.base_price,
        )