from django.test import TestCase

from apps.accounts.models import User
from apps.stores.services.store_service import (
    create_store,
)
from apps.vendors.services.vendor_service import (
    create_vendor,
)

from apps.subscriptions.exceptions import (
    PlanLimitExceeded,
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

    def test_free_plan_blocks_second_store(
        self,
   ):
      create_store(
        vendor=self.vendor,
        created_by=self.user,
        name="First Store",
    )

      with self.assertRaises(
        PlanLimitExceeded
    ):
        create_store(
            vendor=self.vendor,
            created_by=self.user,
            name="Second Store",
        )