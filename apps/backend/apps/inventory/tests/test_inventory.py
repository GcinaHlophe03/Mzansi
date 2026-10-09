from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Category
from apps.inventory.exceptions import (
    InsufficientStock,
)
from apps.inventory.models import (
    InventoryLocation,
    StockMovement,
)
from apps.inventory.services.inventory_service import (
    adjust_stock,
    consume_reservation,
    get_or_create_inventory_level,
    release_reservation,
    reserve_stock,
)
from apps.offerings.models import Offering
from apps.offerings.services.offering_service import (
    create_offering,
)
from apps.products.services.product_service import (
    create_product,
    create_product_variant,
)
from apps.stores.services.store_service import (
    create_store,
)
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class InventoryTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="inventory@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = create_vendor(
            owner=self.user,
            legal_name="Inventory Vendor",
        )

        self.store = create_store(
            vendor=self.vendor,
            created_by=self.user,
            name="Inventory Store",
        )

        category = Category.objects.create(
            name="Test",
            slug="inventory-test",
        )

        offering = create_offering(
            store=self.store,
            category=category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.user,
            title="Test Product",
            base_price=100,
        )

        product = create_product(
            offering=offering,
        )

        self.variant = create_product_variant(
            product=product,
            seller_sku="TEST-001",
        )

        self.location = (
            InventoryLocation.objects.create(
                vendor=self.vendor,
                store=self.store,
                code="MAIN",
                name="Main Warehouse",
            )
        )

        self.level = (
            get_or_create_inventory_level(
                variant=self.variant,
                location=self.location,
            )
        )

        adjust_stock(
            inventory_level=self.level,
            quantity_delta=10,
            movement_type=(
                StockMovement
                .MovementType
                .STOCK_IN
            ),
        )

        self.level.refresh_from_db()

    def test_reservation_reduces_available_stock(
        self,
    ):
        reserve_stock(
            inventory_level=self.level,
            quantity=3,
        )

        self.level.refresh_from_db()

        self.assertEqual(
            self.level.quantity_on_hand,
            10,
        )

        self.assertEqual(
            self.level.quantity_reserved,
            3,
        )

        self.assertEqual(
            self.level.available_quantity,
            7,
        )

    def test_cannot_over_reserve(
        self,
    ):
        with self.assertRaises(
            InsufficientStock
        ):
            reserve_stock(
                inventory_level=self.level,
                quantity=11,
            )

    def test_consuming_reservation_removes_stock(
        self,
    ):
        reservation = reserve_stock(
            inventory_level=self.level,
            quantity=4,
        )

        consume_reservation(
            reservation=reservation,
        )

        self.level.refresh_from_db()

        self.assertEqual(
            self.level.quantity_on_hand,
            6,
        )

        self.assertEqual(
            self.level.quantity_reserved,
            0,
        )

    def test_releasing_reservation_restores_availability(
        self,
    ):
        reservation = reserve_stock(
            inventory_level=self.level,
            quantity=5,
        )

        release_reservation(
            reservation=reservation,
        )

        self.level.refresh_from_db()

        self.assertEqual(
            self.level.quantity_on_hand,
            10,
        )

        self.assertEqual(
            self.level.quantity_reserved,
            0,
        )