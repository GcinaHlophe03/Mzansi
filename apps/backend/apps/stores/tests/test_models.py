from django.test import TestCase

from apps.accounts.models import User
from apps.stores.models import Store
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class StoreModelTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = create_vendor(
            owner=self.user,
            legal_name="Test Vendor",
        )

    def test_only_one_primary_store(
        self,
    ):
        first_store = Store.objects.create(
            vendor=self.vendor,
            name="First Store",
            slug="first-store",
            is_primary=True,
            created_by=self.user,
        )

        second_store = Store.objects.create(
            vendor=self.vendor,
            name="Second Store",
            slug="second-store",
            is_primary=True,
            created_by=self.user,
        )

        first_store.refresh_from_db()

        self.assertFalse(
            first_store.is_primary,
        )

        self.assertTrue(
            second_store.is_primary,
        )