from django.test import TestCase

from apps.accounts.models import (
    Address,
    User,
)


class UserModelTests(TestCase):

    def test_create_user_with_email(self):
        user = User.objects.create_user(
            email="test@mzansi.co.za",
            password="TestPassword123!",
        )

        self.assertEqual(
            user.email,
            "test@mzansi.co.za",
        )

        self.assertTrue(
            user.check_password(
                "TestPassword123!"
            )
        )

        self.assertFalse(
            user.is_staff,
        )

        self.assertFalse(
            user.is_superuser,
        )


    def test_email_is_lowercase(self):
        user = User.objects.create_user(
            email="TEST@MZANSI.CO.ZA",
            password="TestPassword123!",
        )

        self.assertEqual(
            user.email,
            "test@mzansi.co.za",
        )


    def test_create_superuser(self):
        user = User.objects.create_superuser(
            email="admin@mzansi.co.za",
            password="AdminPassword123!",
        )

        self.assertTrue(
            user.is_staff,
        )

        self.assertTrue(
            user.is_superuser,
        )

        self.assertTrue(
            user.is_active,
        )


class AddressModelTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="customer@mzansi.co.za",
            password="CustomerPassword123!",
        )


    def test_address_creation(self):
        address = Address.objects.create(
            user=self.user,
            recipient_name="Test Customer",
            address_line_1="10 Test Road",
            suburb="Umhlanga",
            city="Durban",
            province="KwaZulu-Natal",
            postal_code="4319",
        )

        self.assertEqual(
            address.country,
            "ZA",
        )


    def test_only_one_default_shipping_address(
        self,
    ):
        first_address = Address.objects.create(
            user=self.user,
            recipient_name="Test Customer",
            address_line_1="10 First Road",
            city="Durban",
            province="KwaZulu-Natal",
            postal_code="4001",
            is_default_shipping=True,
        )

        second_address = Address.objects.create(
            user=self.user,
            recipient_name="Test Customer",
            address_line_1="20 Second Road",
            city="Durban",
            province="KwaZulu-Natal",
            postal_code="4001",
            is_default_shipping=True,
        )

        first_address.refresh_from_db()

        self.assertFalse(
            first_address.is_default_shipping,
        )

        self.assertTrue(
            second_address.is_default_shipping,
        )