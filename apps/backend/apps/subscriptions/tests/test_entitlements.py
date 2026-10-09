from django.test import TestCase

from apps.accounts.models import User
from apps.subscriptions.constants import (
    FeatureKeys,
    LimitKeys,
)
from apps.subscriptions.exceptions import (
    PlanLimitExceeded,
)
from apps.subscriptions.services.entitlement_service import (
    get_limit_value,
    has_feature,
    require_within_limit,
)
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class EntitlementTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = create_vendor(
            owner=self.user,
            legal_name="Test Vendor",
        )

    def test_free_plan_allows_products(
        self,
    ):
        self.assertTrue(
            has_feature(
                vendor=self.vendor,
                feature_key=(
                    FeatureKeys
                    .PHYSICAL_PRODUCTS
                ),
            )
        )

    def test_free_plan_blocks_advanced_analytics(
        self,
    ):
        self.assertFalse(
            has_feature(
                vendor=self.vendor,
                feature_key=(
                    FeatureKeys
                    .ADVANCED_ANALYTICS
                ),
            )
        )

    def test_free_plan_store_limit_is_one(
        self,
    ):
        limit = get_limit_value(
            vendor=self.vendor,
            limit_key=LimitKeys.MAX_STORES,
        )

        self.assertEqual(
            limit,
            1,
        )

    def test_limit_exceeded(
        self,
    ):
        with self.assertRaises(
            PlanLimitExceeded
        ):
            require_within_limit(
                vendor=self.vendor,
                limit_key=(
                    LimitKeys.MAX_STORES
                ),
                current_usage=1,
                requested_increment=1,
            )