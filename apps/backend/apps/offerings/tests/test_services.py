from django.test import TestCase

from apps.accounts.models import User
from apps.catalog.models import Category
from apps.offerings.exceptions import (
    OfferingPublicationBlocked,
)
from apps.offerings.models import Offering
from apps.offerings.services.offering_service import (
    create_offering,
    publish_offering,
)
from apps.stores.models import Store
from apps.stores.services.store_service import (
    activate_store,
    create_store,
)
from apps.subscriptions.constants import (
    LimitKeys,
)
from apps.subscriptions.models import (
    PlanLimit,
)
from apps.subscriptions.exceptions import (
    PlanLimitExceeded,
)
from apps.vendors.models import Vendor
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class OfferingServiceTests(TestCase):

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
            name="Electronics",
            slug="electronics",
        )

    def test_create_physical_product_offering(
        self,
    ):
        offering = create_offering(
            store=self.store,
            category=self.category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.user,
            title="Test Laptop",
            base_price=15000,
        )

        self.assertEqual(
            offering.status,
            Offering.Status.DRAFT,
        )

        self.assertEqual(
            offering.slug,
            "test-laptop",
        )

    def test_offering_slugs_are_unique_per_store(
        self,
    ):
        first = create_offering(
            store=self.store,
            category=self.category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.user,
            title="Laptop",
            base_price=10000,
        )

        second = create_offering(
            store=self.store,
            category=self.category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.user,
            title="Laptop",
            base_price=12000,
        )

        self.assertEqual(
            first.slug,
            "laptop",
        )

        self.assertEqual(
            second.slug,
            "laptop-2",
        )

    def test_plan_limit_blocks_extra_offering(
        self,
    ):
        subscription = (
            self.vendor
            .subscriptions
            .get(
                is_current=True,
            )
        )

        plan_limit = (
            PlanLimit.objects
            .get(
                plan=subscription.plan,
                limit__key=(
                    LimitKeys.MAX_PRODUCTS
                ),
            )
        )

        plan_limit.value = 1

        plan_limit.save(
            update_fields=[
                "value",
            ]
        )

        create_offering(
            store=self.store,
            category=self.category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.user,
            title="First Product",
            base_price=100,
        )

        with self.assertRaises(
            PlanLimitExceeded
        ):
            create_offering(
                store=self.store,
                category=self.category,
                offering_type=(
                    Offering
                    .OfferingType
                    .PHYSICAL_PRODUCT
                ),
                created_by=self.user,
                title="Second Product",
                base_price=200,
            )

    def test_unverified_vendor_cannot_publish(
        self,
    ):
        offering = create_offering(
            store=self.store,
            category=self.category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.user,
            title="Laptop",
            base_price=10000,
        )

        with self.assertRaises(
            OfferingPublicationBlocked
        ):
            publish_offering(
                offering=offering,
            )

    def test_verified_vendor_with_active_store_can_publish(
        self,
    ):
        self.vendor.status = (
            Vendor.Status.ACTIVE
        )

        self.vendor.verification_status = (
            Vendor
            .VerificationStatus
            .VERIFIED
        )

        self.vendor.save()

        activate_store(
            store=self.store,
        )

        offering = create_offering(
            store=self.store,
            category=self.category,
            offering_type=(
                Offering
                .OfferingType
                .PHYSICAL_PRODUCT
            ),
            created_by=self.user,
            title="Laptop",
            base_price=10000,
        )

        offering = publish_offering(
            offering=offering,
        )

        self.assertEqual(
            offering.status,
            Offering.Status.ACTIVE,
        )

        self.assertIsNotNone(
            offering.published_at,
        )