from django.test import TestCase

from apps.accounts.models import User
from apps.subscriptions.models import (
    PlanLimit,
    SubscriptionLimit,
    SubscriptionPlan,
    VendorSubscription,
)
from apps.subscriptions.services.subscription_service import (
    change_subscription,
)
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class SubscriptionServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = create_vendor(
            owner=self.user,
            legal_name="Test Vendor",
        )

    def test_new_vendor_receives_free_plan(
        self,
    ):
        subscription = (
            self.vendor
            .subscriptions
            .get(
                is_current=True,
            )
        )

        self.assertEqual(
            subscription.plan.code,
            "FREE",
        )

    def test_change_subscription_keeps_history(
        self,
    ):
        business = (
            SubscriptionPlan.objects.create(
                code="BUSINESS_TEST",
                name="Business Test",
                billing_model=(
                    SubscriptionPlan
                    .BillingModel.FLAT
                ),
                monthly_price=299,
            )
        )

        max_stores = (
            SubscriptionLimit.objects.get(
                key="max_stores",
            )
        )

        PlanLimit.objects.create(
            plan=business,
            limit=max_stores,
            value=3,
        )

        change_subscription(
            vendor=self.vendor,
            new_plan=business,
            billing_interval=(
                VendorSubscription
                .BillingInterval.MONTHLY
            ),
            actor=self.user,
        )

        subscriptions = (
            self.vendor
            .subscriptions
            .order_by(
                "created_at",
            )
        )

        self.assertEqual(
            subscriptions.count(),
            2,
        )

        current = subscriptions.get(
            is_current=True,
        )

        self.assertEqual(
            current.plan.code,
            "BUSINESS_TEST",
        )

        old = subscriptions.get(
            is_current=False,
        )

        self.assertEqual(
            old.status,
            VendorSubscription
            .Status.SUPERSEDED,
        )