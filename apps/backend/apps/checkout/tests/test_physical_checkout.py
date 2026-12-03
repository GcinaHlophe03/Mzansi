from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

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
from apps.payments.models import Payment, PaymentWebhookEvent
from apps.payments.providers.payfast import PayfastGateway, encode_fields, signature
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
    def test_checkout_start_is_scoped_to_buyer_and_request(self):
        payload = {
            "idempotency_key": "checkout-retry",
            "shipping_address": {"city": "Durban", "country": "ZA"},
            "billing_address": {"city": "Durban", "country": "ZA"},
        }
        url = "/api/v1/checkout/start/"
        client = APIClient()
        sessions = []

        for buyer in (self.user, self.owner):
            cart = get_or_create_active_cart(user=buyer)
            add_physical_product(cart=cart, variant=self.variant, quantity=1)
            client.force_authenticate(user=buyer)
            original = client.post(url, payload, format="json")
            self.assertEqual(original.status_code, 201, original.data)
            sessions.append(original.data["id"])

            replay = client.post(url, payload, format="json")
            self.assertEqual(replay.status_code, 201, replay.data)
            self.assertEqual(replay.data["id"], original.data["id"])

            changed = client.post(
                url, {**payload, "coupon_code": "DIFFERENT"}, format="json"
            )
            self.assertEqual(changed.status_code, 400, changed.data)

        self.assertNotEqual(*sessions)

    @override_settings(
        ALLOW_FAKE_PAYMENTS=False,
        PAYFAST_ENABLED=True,
        PAYFAST_SANDBOX=True,
        PAYFAST_MERCHANT_ID="10000000",
        PAYFAST_MERCHANT_KEY="checkout-test-key",
        PAYFAST_PASSPHRASE="test passphrase",
        PUBLIC_API_URL="https://api.example.test",
        WEB_URL="https://web.example.test",
    )
    @patch.object(PayfastGateway, "confirm_notification", return_value=True)
    def test_verified_payfast_settlement_is_applied_once(self, confirm_notification):
        cart = get_or_create_active_cart(user=self.user)
        add_physical_product(cart=cart, variant=self.variant, quantity=1)
        client = APIClient()
        client.force_authenticate(user=self.user)
        result = client.post("/api/v1/checkout/start/", {
            "idempotency_key": "payfast",
            "shipping_address": {"city": "Durban", "country": "ZA"},
            "billing_address": {"city": "Durban", "country": "ZA"},
        }, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        payment = Payment.objects.get(pk=result.data["payment"]["id"])
        self.assertEqual(payment.status, Payment.Status.PENDING)
        form = result.data["payment"]["checkout_form"]
        self.assertEqual(form["url"], "https://sandbox.payfast.co.za/eng/process")
        self.assertEqual(form["fields"]["m_payment_id"], str(payment.id))
        self.assertNotIn("passphrase", form["fields"])

        fields = {
            "m_payment_id": str(payment.id),
            "pf_payment_id": "78901",
            "payment_status": "COMPLETE",
            "merchant_id": "10000000",
            "amount_gross": format(payment.amount, ".2f"),
        }
        encoded = encode_fields(fields.items())
        url = "/api/v1/payments/payfast/notify/"
        content_type = "application/x-www-form-urlencoded"
        unsigned = client.post(url, encoded, content_type=content_type)
        self.assertEqual(unsigned.status_code, 400)
        confirm_notification.assert_not_called()

        wrong_amount = encode_fields({**fields, "amount_gross": "0.01"}.items())
        mismatch = client.post(
            url,
            f"{wrong_amount}&signature={signature(wrong_amount)}",
            content_type=content_type,
        )
        self.assertEqual(mismatch.status_code, 400)
        confirm_notification.assert_not_called()

        signed = f"{encoded}&signature={signature(encoded)}"
        for _ in range(2):
            response = client.post(url, signed, content_type=content_type)
            self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        cart.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(cart.status, cart.Status.CONVERTED)
        self.assertEqual(PaymentWebhookEvent.objects.filter(processed=True).count(), 1)
        self.assertEqual(payment.order.checkout_session.status, "COMPLETED")
