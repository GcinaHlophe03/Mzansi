from django.test import TestCase

from apps.accounts.models import User
from apps.vendors.models import VendorMembership
from apps.vendors.services.vendor_service import (
    create_vendor,
)


class VendorServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@mzansi.co.za",
            password="Password123!",
        )

    def test_create_vendor_creates_owner(
        self,
    ):
        vendor = create_vendor(
            owner=self.user,
            legal_name="Mzansi Test Traders",
        )

        membership = (
            VendorMembership.objects.get(
                vendor=vendor,
                user=self.user,
            )
        )

        self.assertEqual(
            membership.role,
            VendorMembership.Role.OWNER,
        )

        self.assertEqual(
            membership.status,
            VendorMembership.Status.ACTIVE,
        )