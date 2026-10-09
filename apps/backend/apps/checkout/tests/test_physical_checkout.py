from django.test import TestCase

from apps.accounts.models import User
from apps.catalog.models import Category
from apps.carts.services.cart_service import (
    add_physical_product,
    get_or_create_active_cart,
)
from apps.checkout.services.checkout_service import (
    begin_checkout,
)
from apps.finance.models import (
    VendorBalance,
)
from apps.inventory.models import (
    InventoryLocation,
    StockMovement,
)
from apps.inventory.services.inventory_service import (
    adjust_stock,
    get_or_create_inventory_level,
)
from apps.offerings.models import Offering
from apps.offerings.services.offering_service import (
    create_offering,
)
from apps.payments.services.payment_service import (
    mark_payment_paid,
)
from apps.products.services.product_service import (
    create_product,
    create_product_variant,
)
from apps.shipping.models import (
    ShippingMethod,
)
from apps.stores.services.store_service import (
    create_store,
)
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class PhysicalCheckoutTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="buyer@mzansi.co.za",
            password="Password123!",
        )

        self.owner = User.objects.create_user(
            email="seller@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = create_vendor(
            owner=self.owner,
            legal_name="Seller Business",
        )

        self.store = create_store(
            vendor=self.vendor,
            created_by=self.owner,
            name="Seller Store",
        )

        category = Category.objects.create(
            name="Electronics",
            slug="checkout-electronics",
        )

        offering = create_offering(
            store=self.store,
            category=category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.owner,
            title="Test Laptop",
            base_price=1000,
        )

        product = create_product(
            offering=offering,
        )

        self.variant = (
            create_product_variant(
                product=product,
                seller_sku="LAPTOP-1",
            )
        )

        location = (
            InventoryLocation.objects
            .create(
                vendor=self.vendor,
                store=self.store,
                code="MAIN",
                name="Main Warehouse",
            )
        )

        level = (
            get_or_create_inventory_level(
                variant=self.variant,
                location=location,
            )
        )

        adjust_stock(
            inventory_level=level,
            quantity_delta=5,
            movement_type=(
                StockMovement
                .MovementType
                .STOCK_IN
            ),
        )

        ShippingMethod.objects.create(
            store=self.store,
            name="Standard",
            code="STANDARD",
            flat_rate=100,
            is_default=True,
        )

    def test_complete_checkout(
        self,
    ):
        cart = get_or_create_active_cart(
            user=self.user
        )

        add_physical_product(
            cart=cart,
            variant=self.variant,
            quantity=2,
        )

        session = begin_checkout(
            cart=cart,
            idempotency_key=(
                "test-checkout-001"
            ),
            shipping_address_snapshot={
                "city": "Durban",
                "country": "ZA",
            },
            billing_address_snapshot={
                "city": "Durban",
                "country": "ZA",
            },
        )

        order = session.order

        self.assertEqual(
            order.total_amount,
            2100,
        )

        payment = order.payments.get()

        mark_payment_paid(
            payment=payment
        )

        order.refresh_from_db()

        self.assertEqual(
            order.payment_status,
            order.PaymentStatus.PAID,
        )

        self.variant.refresh_from_db()

        level = (
            self.variant
            .inventory_levels
            .get()
        )

        self.assertEqual(
            level.quantity_on_hand,
            3,
        )

        balance = (
            VendorBalance.objects.get(
                vendor=self.vendor
            )
        )

        self.assertGreater(
            balance.pending_balance,
            0,
        )