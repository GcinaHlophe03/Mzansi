from django.test import TestCase

from apps.accounts.models import User
from apps.stores.services.store_service import (
    create_store,
)
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class StoreServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = create_vendor(
            owner=self.user,
            legal_name="Test Vendor",
        )

    def test_first_store_becomes_primary(
        self,
    ):
        store = create_store(
            vendor=self.vendor,
            created_by=self.user,
            name="Test Store",
        )

        self.assertTrue(
            store.is_primary,
        )

    def test_duplicate_store_name_gets_unique_slug(
        self,
    ):
        first = create_store(
            vendor=self.vendor,
            created_by=self.user,
            name="Tech Store",
        )

        second = create_store(
            vendor=self.vendor,
            created_by=self.user,
            name="Tech Store",
        )

        self.assertEqual(
            first.slug,
            "tech-store",
        )

        self.assertEqual(
            second.slug,
            "tech-store-2",
        )