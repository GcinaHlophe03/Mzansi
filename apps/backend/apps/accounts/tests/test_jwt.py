from django.test import TestCase

from apps.accounts.models import User
from apps.accounts.services.jwt_service import (
    InvalidRefreshToken,
    create_token_pair,
    decode_access_token,
    rotate_refresh_token,
)


class JWTTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="jwt@mzansi.co.za",
            password="SecurePassword123!",
        )

    def test_access_token_contains_user(
        self,
    ):
        tokens = create_token_pair(
            user=self.user
        )

        payload = decode_access_token(
            tokens["access"]
        )

        self.assertEqual(
            payload["sub"],
            str(self.user.id),
        )

        self.assertEqual(
            payload["type"],
            "access",
        )

    def test_refresh_rotates(
        self,
    ):
        tokens = create_token_pair(
            user=self.user
        )

        replacement = (
            rotate_refresh_token(
                refresh_token=(
                    tokens["refresh"]
                )
            )
        )

        self.assertNotEqual(
            tokens["refresh"],
            replacement["refresh"],
        )

    def test_old_refresh_cannot_be_reused(
        self,
    ):
        tokens = create_token_pair(
            user=self.user
        )

        rotate_refresh_token(
            refresh_token=(
                tokens["refresh"]
            )
        )

        with self.assertRaises(
            InvalidRefreshToken
        ):
            rotate_refresh_token(
                refresh_token=(
                    tokens["refresh"]
                )
            )