from django.db import IntegrityError
from django.test import TestCase

from apps.accounts.models import User
from apps.vendors.models import (
    Vendor,
    VendorMembership,
)


class VendorMembershipTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@mzansi.co.za",
            password="Password123!",
        )

        self.vendor = Vendor.objects.create(
            legal_name="Test Business",
            created_by=self.user,
        )

    def test_membership_creation(self):
        membership = (
            VendorMembership.objects.create(
                vendor=self.vendor,
                user=self.user,
                role=VendorMembership.Role.OWNER,
                status=(
                    VendorMembership.Status.ACTIVE
                ),
            )
        )

        self.assertEqual(
            membership.role,
            VendorMembership.Role.OWNER,
        )

    def test_duplicate_membership_not_allowed(
        self,
    ):
        VendorMembership.objects.create(
            vendor=self.vendor,
            user=self.user,
        )

        with self.assertRaises(
            IntegrityError
        ):
            VendorMembership.objects.create(
                vendor=self.vendor,
                user=self.user,
            )