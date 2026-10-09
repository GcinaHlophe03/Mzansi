from django.test import TestCase

from apps.accounts.models import User
from apps.stores.exceptions import (
    StorePublicationBlocked,
)
from apps.stores.models import Store
from apps.stores.services.store_service import (
    activate_store,
    create_store,
)
from apps.vendors.models import Vendor
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class StorePublicationTests(TestCase):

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

    def test_unverified_vendor_cannot_publish_store(
        self,
    ):
        with self.assertRaises(
            StorePublicationBlocked
        ):
            activate_store(
                store=self.store,
            )

    def test_verified_vendor_can_publish_store(
        self,
    ):
        self.vendor.status = (
            Vendor.Status.ACTIVE
        )

        self.vendor.verification_status = (
            Vendor.VerificationStatus
            .VERIFIED
        )

        self.vendor.save()

        store = activate_store(
            store=self.store,
        )

        self.assertEqual(
            store.status,
            Store.Status.ACTIVE,
        )

        self.assertIsNotNone(
            store.published_at,
        )