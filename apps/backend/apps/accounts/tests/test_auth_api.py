from rest_framework.test import (
    APITestCase,
)


class AuthenticationAPITests(
    APITestCase
):

    def test_registration_requires_terms_acceptance(self):
        payload = {"email": "no-consent@example.test", "password": "SecurePassword123!"}
        for fields in (payload, {**payload, "terms_accepted": False}):
            response = self.client.post("/api/v1/auth/register/", fields, format="json")
            self.assertEqual(response.status_code, 400)

    def test_register_login_and_me(
        self,
    ):
        register = self.client.post(
            "/api/v1/auth/register/",
            {
                "email": (
                    "api@mzansi.co.za"
                ),
                "password": (
                    "SecurePassword123!"
                ),
                "terms_accepted": True,
                "first_name": "API",
                "last_name": "User",
            },
            format="json",
        )

        self.assertEqual(
            register.status_code,
            201,
        )

        login = self.client.post(
            "/api/v1/auth/login/",
            {
                "email": (
                    "api@mzansi.co.za"
                ),
                "password": (
                    "SecurePassword123!"
                ),
            },
            format="json",
        )

        self.assertEqual(
            login.status_code,
            200,
        )

        self.assertIn(
            "access",
            login.data,
        )

        self.assertIn(
            "refresh",
            login.data,
        )

        access = login.data[
            "access"
        ]

        self.client.credentials(
            HTTP_AUTHORIZATION=(
                f"Bearer {access}"
            )
        )

        me = self.client.get(
            "/api/v1/auth/me/"
        )

        self.assertEqual(
            me.status_code,
            200,
        )

        self.assertEqual(
            me.data["email"],
            "api@mzansi.co.za",
        )

        changed = self.client.patch(
            "/api/v1/auth/me/", {"first_name": "Updated", "is_staff": True, "email_verified": True}, format="json",
        )
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.data["first_name"], "Updated")
        self.assertFalse(changed.data["is_staff"])
        self.assertFalse(changed.data["email_verified"])
