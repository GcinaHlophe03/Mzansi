from datetime import datetime, timedelta, timezone as utc_timezone
from urllib.parse import urlencode
from unittest.mock import patch
from urllib.error import HTTPError
from uuid import uuid4

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.payments.models import PaymentWebhookEvent
from apps.payments.providers.payfast import encode_fields, signature
from apps.stores.models import Store
from apps.stores.services.store_service import create_store
from apps.subscriptions.models import PayfastMandate, SubscriptionPlan
from apps.subscriptions.selectors.subscription_selectors import get_current_subscription
from apps.subscriptions.services.entitlement_service import _entitlement_plan
from apps.vendors.models import Vendor
from apps.vendors.services.vendor_service import create_vendor


@override_settings(
    PAYFAST_ENABLED=True, PAYFAST_BUSINESS_BILLING_ENABLED=True, PAYFAST_BUSINESS_PLAN_CODE="DIRECTORY",
    PAYFAST_MERCHANT_ID="10000100", PAYFAST_MERCHANT_KEY="sandbox-key", PAYFAST_PASSPHRASE="fixture-secret",
    PAYFAST_SANDBOX=True, WEB_URL="https://web.example.test", PUBLIC_API_URL="https://api.example.test",
)
class PayfastBusinessBillingTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(email="billing-owner@example.test")
        self.vendor = create_vendor(owner=self.owner, legal_name="Billing Example")
        self.vendor.status = Vendor.Status.ACTIVE
        self.vendor.verification_status = Vendor.VerificationStatus.VERIFIED
        self.vendor.save()
        store = create_store(vendor=self.vendor, name="Billing Example", created_by=self.owner)
        store.status = Store.Status.ACTIVE
        store.save()
        self.plan = SubscriptionPlan.objects.create(
            code="DIRECTORY", name="Directory Monthly", monthly_price="99.00",
            billing_model=SubscriptionPlan.BillingModel.FLAT, currency="ZAR",
        )
        self.client = APIClient()
        self.billing_url = f"/api/v1/directory/my-businesses/{store.pk}/billing/"
        self.callback_url = "/api/v1/directory/billing/payfast/notify/"
        self.token = str(uuid4())

    def notify(self, mandate, ref, amount="99.00", **extra):
        fields = {
            "m_payment_id": str(mandate.pk), "pf_payment_id": ref, "amount_gross": amount,
            "merchant_id": "10000100", "payment_status": "COMPLETE", "token": self.token, **extra,
        }
        fields["signature"] = signature(encode_fields(fields.items()))
        return self.client.post(self.callback_url, urlencode(fields), content_type="application/x-www-form-urlencoded")

    @patch("apps.subscriptions.services.payfast_billing.build_opener")
    @patch("apps.subscriptions.services.payfast_billing.timezone.now")
    def test_cancel_request_matches_payfast_sdk_and_requires_confirmed_success(self, now, opener):
        from apps.subscriptions.services.payfast_billing import cancel_at_payfast

        now.return_value = datetime(2026, 12, 10, 8, 30, tzinfo=utc_timezone.utc)
        client = opener.return_value
        response = client.open.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = b'{"status":"success"}'
        self.assertTrue(cancel_at_payfast(self.token))
        request = client.open.call_args.args[0]
        headers = {name.lower(): value for name, value in request.header_items()}
        self.assertEqual(request.get_method(), "PUT")
        self.assertEqual(request.full_url, f"https://api.payfast.co.za/subscriptions/{self.token}/cancel?testing=true")
        self.assertEqual(headers["timestamp"], "2026-12-10T10:30:00+0200")
        self.assertEqual(headers["signature"], "86a353afb3bdcba2c098a82b6c53bc36")

        response.read.return_value = b'{"status":"failed","code":200}'
        self.assertFalse(cancel_at_payfast(self.token))
        response.read.return_value = b'{"status":"success","code":400}'
        self.assertFalse(cancel_at_payfast(self.token))
        client.open.side_effect = HTTPError(request.full_url, 401, "Unauthorized", None, None)
        with self.assertLogs("apps.subscriptions.services.payfast_billing", level="WARNING") as logs:
            self.assertFalse(cancel_at_payfast(self.token))
        self.assertIn("HTTP 401", logs.output[0])
        self.assertNotIn(self.token, logs.output[0])

    @patch("apps.payments.providers.payfast.PayfastGateway.confirm_notification", return_value=True)
    def test_live_checkout_and_finance_are_separate_from_sandbox(self, confirm):
        self.client.force_authenticate(self.owner)
        order = {"action": "ENROL", "plan_code": "DIRECTORY", "amount": "99.00"}
        self.assertEqual(self.client.post(self.billing_url, order).status_code, 200)
        sandbox = PayfastMandate.objects.get(sandbox=True)
        self.assertEqual(self.notify(sandbox, "444").status_code, 200)
        with override_settings(PAYFAST_SANDBOX=False):
            billing = self.client.get(self.billing_url).data
            self.assertEqual(billing["status"], "FREE")
            self.assertIsNone(billing["paid_through"])
            self.assertNotEqual(_entitlement_plan(self.vendor), self.plan)
            checkout = self.client.post(self.billing_url, order)
            self.assertEqual(checkout.status_code, 200, checkout.data)
            self.assertEqual(checkout.data["checkout_form"]["url"], "https://www.payfast.co.za/eng/process")
            live = PayfastMandate.objects.get(sandbox=False)
            self.assertEqual(self.notify(live, "444", token=str(uuid4())).status_code, 200)

        ledger = "/api/v1/directory/dashboard/admin/finance/subscriptions/"
        self.assertEqual(self.client.get(ledger).status_code, 403)
        staff = User.objects.create_superuser(email="finance-test@example.test", password="Finance-test-123!")
        self.client.force_authenticate(staff)
        for mode in ("live", "sandbox"):
            response = self.client.get(ledger, {"mode": mode})
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["count"], 1)
            self.assertEqual(response.data["gross_received"], "99.00")
            self.assertEqual(response.data["results"][0]["payment_reference"], "444")
            self.assertEqual(response.data["results"][0]["business"], self.vendor.legal_name)

    @override_settings(PAYFAST_BUSINESS_PLAN_CODE="", PAYFAST_BUSINESS_PLAN_CODES=[])
    @patch("apps.payments.providers.payfast.PayfastGateway.confirm_notification", return_value=True)
    def test_onboarding_offers_and_checkout_before_publication(self, confirm):
        plans = self.client.get("/api/v1/directory/business-plans/")
        self.assertEqual(plans.data["availability"], "AVAILABLE")
        with override_settings(PAYFAST_PASSPHRASE="", WEB_URL="http://web.example.test"):
            with self.assertLogs("apps.payments.services.payment_service", level="WARNING") as logs:
                unavailable = self.client.get("/api/v1/directory/business-plans/").data
            self.assertEqual(unavailable["availability"], "PAYFAST_CONFIGURATION_INCOMPLETE")
            self.assertEqual(unavailable["offers"], [])
            self.assertEqual(unavailable["missing_settings"], ["PAYFAST_PASSPHRASE", "WEB_URL"])
            self.assertIn("Payfast configuration incomplete. Check: PAYFAST_PASSPHRASE, WEB_URL", logs.output[0])
            self.assertNotIn("sandbox-key", logs.output[0])
            self.assertNotIn("web.example.test", logs.output[0])
        with override_settings(PAYFAST_BUSINESS_PLAN_CODE="UNKNOWN"):
            unavailable = self.client.get("/api/v1/directory/business-plans/").data
            self.assertEqual(unavailable["availability"], "NO_ELIGIBLE_PLANS")
        self.assertEqual({plan["code"]: plan["monthly_price"] for plan in plans.data["offers"]}, {
            "DIRECTORY_BASIC": "99.00", "DIRECTORY_GROWTH": "199.00", "DIRECTORY_PREMIUM": "299.00",
        })
        store = self.vendor.stores.get()
        store.status = Store.Status.DRAFT
        store.save()
        self.client.force_authenticate(self.owner)
        data = {"action": "ENROL", "plan_code": "DIRECTORY_PREMIUM", "amount": "299.00"}
        self.assertEqual(self.client.get(self.billing_url).data["availability"], "APPLICATION_REQUIRED")
        self.assertEqual(self.client.post(self.billing_url, data).status_code, 400)
        store.directory_review_state = Store.DirectoryReviewState.SUBMITTED
        store.save()
        checkout = self.client.post(self.billing_url, data)
        self.assertEqual(checkout.status_code, 200, checkout.data)
        self.assertEqual(checkout.data["checkout_form"]["fields"]["amount"], "299.00")
        self.assertEqual(self.notify(PayfastMandate.objects.get(), "121", amount="299.00").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/stores/{store.slug}/").status_code, 404)
        self.assertTrue(self.client.get(self.billing_url).data["can_cancel"])

    @patch("apps.payments.providers.payfast.PayfastGateway.confirm_notification", return_value=True)
    def test_signup_renewal_replay_cancellation_and_expiration(self, validate):
        stranger = User.objects.create_user(email="billing-stranger@example.test")
        self.client.force_authenticate(stranger)
        self.assertEqual(self.client.get(self.billing_url).status_code, 404)
        self.client.force_authenticate(self.owner)
        with override_settings(PAYFAST_BUSINESS_BILLING_ENABLED=False):
            self.assertIsNone(self.client.get(self.billing_url).data["offer"])
        self.assertEqual(self.client.get(self.billing_url).data["offer"]["monthly_price"], "99.00")
        order = {"action": "ENROL", "plan_code": "DIRECTORY", "amount": "99.00"}
        self.assertEqual(self.client.post(self.billing_url, {**order, "amount": "1.00"}).status_code, 400)
        started = self.client.post(self.billing_url, order)
        self.assertEqual(started.status_code, 200, started.data)
        fields = started.data["checkout_form"]["fields"]
        self.assertEqual([fields[k] for k in ("frequency", "cycles", "recurring_amount")], ["3", "0", "99.00"])
        self.assertNotIn("fixture-secret", str(fields))
        mandate = PayfastMandate.objects.get()
        self.assertEqual(fields["m_payment_id"], str(mandate.pk))
        self.assertEqual(self.client.get(self.billing_url).data["status"], "PENDING")
        self.assertEqual(self.client.post(self.billing_url, order).status_code, 400)
        self.assertNotEqual(get_current_subscription(self.vendor).plan, self.plan)

        self.assertEqual(self.notify(mandate, "111", amount="98.00").status_code, 400)
        validate.return_value = False
        self.assertEqual(self.notify(mandate, "111").status_code, 400)
        validate.return_value = True
        self.assertEqual(self.notify(mandate, "111").status_code, 200)
        self.assertEqual(self.notify(mandate, "111").status_code, 200)
        self.assertEqual(PaymentWebhookEvent.objects.count(), 1)
        subscription = get_current_subscription(self.vendor)
        self.assertEqual(subscription.plan, self.plan)
        self.assertEqual(self.notify(mandate, "112", token=str(uuid4())).status_code, 409)
        self.assertEqual(self.notify(mandate, "112").status_code, 409)

        first_end = subscription.current_period_end
        with patch("apps.subscriptions.services.payfast_billing.timezone.now", return_value=first_end):
            self.assertEqual(self.notify(mandate, "112").status_code, 200)
        subscription.refresh_from_db()
        self.assertGreater(subscription.current_period_end, first_end)
        with patch("apps.api.v1.directory.billing.cancel_at_payfast", return_value=False):
            self.assertEqual(self.client.post(self.billing_url, {"action": "CANCEL_RENEWAL"}).status_code, 503)
        with patch("apps.api.v1.directory.billing.cancel_at_payfast", return_value=True):
            result = self.client.post(self.billing_url, {"action": "CANCEL_RENEWAL"})
        self.assertEqual(result.data["billing"]["status"], "CANCELLED")
        self.assertEqual(_entitlement_plan(self.vendor), self.plan)
        with patch("apps.subscriptions.services.entitlement_service.timezone.now",
                   return_value=subscription.current_period_end + timedelta(days=1)):
            self.assertNotEqual(_entitlement_plan(self.vendor), self.plan)

    @override_settings(PAYSTACK_SECRET_KEY="sk_test_fixture", PAYFAST_ENABLED=False)
    @patch("apps.payments.providers.paystack.PaystackGateway.request")
    def test_paystack_monthly(self, api):
        import hmac
        import json

        self.client.force_authenticate(user=self.owner)
        def gateway(path, payload=None):
            if path == "plan":
                self.assertEqual(payload["amount"], 9900)
                self.assertEqual(payload["interval"], "monthly")
                return {"id": 22, "plan_code": "PLN_test"}
            self.assertEqual(path, "transaction/initialize")
            self.assertEqual(payload["plan"], "PLN_test")
            return {"reference": payload["reference"], "authorization_url": "https://checkout.paystack.com/demo"}

        api.side_effect = gateway
        response = self.client.post(self.billing_url, {"action":"ENROL","plan_code":"DIRECTORY","amount":"99.00"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["checkout_form"]["method"], "GET")
        mandate = PayfastMandate.objects.get()
        charge = dict(id=321, reference=f"monthly-{mandate.pk}", domain="test", currency="ZAR",
                      amount=9900, plan="PLN_test", customer={"id": 23}, status="success")
        def notify():
            body = json.dumps({"event":"charge.success", "data":charge}).encode()
            return self.client.post("/api/v1/payments/paystack/webhook/", body, content_type="application/json",
                HTTP_X_PAYSTACK_SIGNATURE=hmac.digest(b"sk_test_fixture", body, "sha512").hex())
        api.side_effect = [{**charge, "amount":1}, charge, [{"subscription_code":"SUB_test"}]]
        self.assertEqual(notify().status_code, 409)
        self.assertEqual(notify().status_code, 200)
        self.assertEqual(notify().status_code, 200)
        self.assertEqual(self.client.get(self.billing_url).data["status"], "ACTIVE")
        first_end = get_current_subscription(self.vendor).current_period_end
        charge.update(id=322, reference="renewal-2")
        api.side_effect = [charge, [{"subscription_code":"SUB_test"}]]
        with patch("django.utils.timezone.now", return_value=first_end):
            self.assertEqual(notify().status_code, 200)
            self.assertEqual(notify().status_code, 200)
        self.assertGreater(get_current_subscription(self.vendor).current_period_end, first_end)
        api.side_effect = [{"subscription_code":"SUB_test","email_token":"test-token"}, {}]
        result = self.client.post(self.billing_url, {"action":"CANCEL_RENEWAL"})
        self.assertEqual(result.data["billing"]["status"], "CANCELLED")

    @override_settings(PAYSTACK_SECRET_KEY="sk_test_fixture", PAYFAST_BUSINESS_PLAN_CODE="",
                       PAYFAST_BUSINESS_PLAN_CODES=[])
    @patch("apps.payments.providers.paystack.PaystackGateway.request")
    def test_resume_and_discard_sandbox_plans(self, api):
        self.client.force_authenticate(self.owner)
        for index, (tier, price) in enumerate([("BASIC", 99), ("GROWTH", 199), ("PREMIUM", 299)], 1):
            def gateway(path, payload):
                self.assertEqual(payload["amount"], price * 100)
                if path == "plan":
                    return {"id": index, "plan_code": f"PLN_{index}"}
                self.assertEqual(path, "transaction/initialize")
                return {"reference": payload["reference"],
                        "authorization_url": f"https://checkout.paystack.com/demo{index}"}

            api.side_effect = gateway
            response = self.client.post(self.billing_url, {
                "action": "ENROL", "plan_code": f"DIRECTORY_{tier}", "amount": f"{price}.00",
            })
            self.assertEqual(response.status_code, 200, response.data)
            status = self.client.get(self.billing_url).data
            self.assertTrue(status["can_resume"])
            self.assertEqual(status["status"], "PENDING")
            self.assertIn(f"R{price}.00", status["pending_plan"])
            command = {"pending_id": status["pending_id"], "action": "RESUME"}
            self.assertEqual(self.client.post(self.billing_url, command).data, response.data)
            self.assertEqual(api.call_count, 2 * index)
            discard = {**command, "action": "DISCARD_TEST"}
            self.assertEqual(self.client.post(self.billing_url, discard).data["billing"]["status"], "FREE")
            self.assertEqual(self.client.post(self.billing_url, command).status_code, 404)

    @override_settings(PAYFAST_SANDBOX=False)
    def test_live_pending_checkout_cannot_be_discarded(self):
        self.client.force_authenticate(self.owner)
        self.client.post(self.billing_url, {"action":"ENROL","plan_code":"DIRECTORY","amount":"99.00"})
        status = self.client.get(self.billing_url).data
        self.assertEqual(status["status"], "PENDING")
        result = self.client.post(self.billing_url, {"action":"DISCARD_TEST","pending_id":status["pending_id"]})
        self.assertEqual(result.status_code, 400)
        self.assertIsNone(PayfastMandate.objects.get().cancelled_at)

    @override_settings(EFT_RECIPIENT={"account_holder":"Test", "bank_name":"Example Bank",
                                    "branch_code":"123456","account_number":"12345678","account_type":"Current"},
                       PAYFAST_ENABLED=False)
    def test_live_eft_without_gateway(self):
        self.client.force_authenticate(self.owner)
        queue = "/api/v1/directory/dashboard/admin/eft/"
        order = {"action":"EFT","plan_code":"DIRECTORY","amount":"99.00"}
        self.assertEqual(self.client.post(self.billing_url, {**order,"amount":"1.00"}).status_code, 400)
        response = self.client.post(self.billing_url, order)
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data["billing"]
        self.assertEqual(data["status"], "PENDING")
        self.assertEqual(data["eft"]["recipient"]["account_number"], "12345678")
        self.assertEqual(self.client.post(self.billing_url, order).status_code, 400)
        self.assertNotEqual(_entitlement_plan(self.vendor), self.plan)
        self.assertEqual(self.client.get(queue).status_code, 403)
        limited = User.objects.create_user(email="unprivileged@example.test", is_staff=True)
        self.client.force_authenticate(limited)
        self.assertEqual(self.client.get(queue).status_code, 403)
        self.assertEqual(self.client.get(self.billing_url).status_code, 404)
        staff = User.objects.create_user(email="finance@example.test", is_staff=True, is_superuser=True)
        self.client.force_authenticate(staff)
        rows = self.client.get(queue).data["results"]
        decision = queue + str(rows[0]["id"]) + "/"
        verify = {"action":"APPROVE","reference":data["eft"]["reference"],"amount":"99.00","bank_id":"bank-001"}
        for field, value in (("amount","1.00"),("reference","OTHER"),("bank_id","")):
            self.assertEqual(self.client.post(decision, {**verify,field:value}).status_code, 400)
        self.assertEqual(self.client.post(decision, verify).status_code, 200)
        self.assertEqual(self.client.post(decision, verify).status_code, 404)
        self.assertEqual(self.client.get(queue).data["count"], 0)
        self.assertEqual(_entitlement_plan(self.vendor), self.plan)
        ledger = self.client.get("/api/v1/directory/dashboard/admin/finance/subscriptions/?mode=live")
        self.assertEqual(ledger.data["gross_received"], "99.00")
        self.client.force_authenticate(self.owner)
        active = self.client.get(self.billing_url).data
        self.assertEqual(active["status"], "ACTIVE")
        self.assertFalse(active["can_cancel"])
        self.assertTrue(active["manual"])
        with patch("django.utils.timezone.now", return_value=get_current_subscription(self.vendor).current_period_end):
            self.assertNotEqual(_entitlement_plan(self.vendor), self.plan)
            renewal = self.client.post(self.billing_url, order).data["billing"]
        self.client.force_authenticate(staff)
        verify["reference"] = renewal["eft"]["reference"]
        decision = queue + str(renewal["pending_id"]) + "/"
        self.assertEqual(self.client.post(decision, verify).status_code, 400)
        self.assertEqual(self.client.post(decision, {**verify,"action":"REJECT"}).status_code, 200)
        self.assertEqual(self.client.get(queue).data["count"], 0)

    @override_settings(EFT_RECIPIENT={"account_number": "12345678"})
    def test_incomplete_eft_is_closed(self):
        self.client.force_authenticate(self.owner)
        self.assertFalse(self.client.get(self.billing_url).data["eft_enabled"])
        result = self.client.post(self.billing_url, {"action":"EFT","plan_code":"DIRECTORY","amount":"99.00"})
        self.assertEqual(result.status_code, 400)
        self.assertFalse(PayfastMandate.objects.exists())

    @override_settings(EFT_RECIPIENT={"account_holder":"Test","account_type":"Current","bank_name":"Bank",
                                    "branch_code":"123456","account_number":"12345678"})
    def test_switch_unfinished_live_payfast_to_eft(self):
        self.client.force_authenticate(self.owner)
        order = {"action":"ENROL","plan_code":"DIRECTORY","amount":"99.00"}
        with override_settings(PAYFAST_SANDBOX=False):
            self.assertEqual(self.client.post(self.billing_url, order).status_code, 200)
        status = self.client.get(self.billing_url).data
        self.assertEqual(status["availability"], "UNFINISHED_PAYFAST")
        close = {"action":"CLOSE_UNPAID_PAYFAST","pending_id":status["unpaid_payfast"]["id"]}
        self.assertEqual(self.client.post(self.billing_url, close).status_code, 400)
        close["confirmed_unpaid"] = True
        self.assertEqual(self.client.post(self.billing_url, {**close,"pending_id":str(uuid4())}).status_code, 400)
        result = self.client.post(self.billing_url, close)
        self.assertTrue(result.data["billing"]["eft_enabled"])
        self.assertEqual(self.client.post(self.billing_url, close).status_code, 400)
        result = self.client.post(self.billing_url, {**order,"action":"EFT"})
        self.assertTrue(result.data["billing"]["eft"]["reference"])

    @override_settings(EFT_RECIPIENT={"account_holder":"Test","account_type":"Current","bank_name":"Bank",
                                    "branch_code":"123456","account_number":"12345678"})
    @patch("apps.payments.providers.payfast.PayfastGateway.confirm_notification", return_value=True)
    def test_paid_live_checkout_protected_after_mode_change(self, confirm):
        self.client.force_authenticate(self.owner)
        with override_settings(PAYFAST_SANDBOX=False):
            self.client.post(self.billing_url, {"action":"ENROL","plan_code":"DIRECTORY","amount":"99.00"})
            mandate = PayfastMandate.objects.get()
            self.assertEqual(self.notify(mandate,"6677").status_code,200)
        status = self.client.get(self.billing_url).data
        self.assertEqual(status["status"],"ACTIVE")
        self.assertIsNone(status["unpaid_payfast"])
        self.assertFalse(status["offers"])
        self.assertEqual(self.client.post(self.billing_url, {"action":"CLOSE_UNPAID_PAYFAST",
            "pending_id":str(mandate.pk),"confirmed_unpaid":True}).status_code,400)
