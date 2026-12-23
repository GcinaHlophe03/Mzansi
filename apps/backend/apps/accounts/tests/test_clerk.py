from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User


@override_settings(CLERK_ISSUER="https://clerk.example.test", CLERK_ALLOWED_ORIGINS=["https://web.example.test"])
class ClerkAccountTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def token(self, origin="https://web.example.test"):
        now = datetime.now(timezone.utc)
        return jwt.encode({
            "iss": "https://clerk.example.test", "sub": "user_clerk_account",
            "azp": origin, "sid": "sess_1", "iat": now, "nbf": now,
            "exp": now + timedelta(minutes=1),
        }, self.key, algorithm="RS256", headers={"kid": "test"})

    @patch("apps.accounts.api.clerk_views.get_clerk_profile", return_value=({}, "buyer@example.test"))
    @patch("apps.accounts.clerk_auth.clerk_keys")
    def test_existing_account_requires_password_and_wrong_origin_fails(self, keys, profile):
        keys.return_value.get_signing_key_from_jwt.return_value = SimpleNamespace(key=self.key.public_key())
        user = User.objects.create_user(email="buyer@example.test", password="KnownPassword123!")
        client = APIClient()
        route = "/api/v1/auth/clerk/link/"
        client.credentials(HTTP_AUTHORIZATION="Bearer " + self.token("https://other.example.test"))
        self.assertEqual(client.post(route, {}, format="json").status_code, 401)
        profile.assert_not_called()
        client.credentials(HTTP_AUTHORIZATION="Bearer " + self.token())
        self.assertEqual(client.post(route, {}, format="json").status_code, 409)
        self.assertEqual(client.post(route, {"legacy_password": "wrong"}, format="json").status_code, 409)
        linked = client.post(route, {"legacy_password": "KnownPassword123!"}, format="json")
        self.assertEqual(linked.status_code, 200, linked.data)
        user.refresh_from_db()
        self.assertEqual(user.clerk_subject, "user_clerk_account")
        self.assertEqual(client.get("/api/v1/auth/me/").status_code, 200)

    @patch("apps.accounts.api.clerk_views.get_clerk_profile")
    @patch("apps.accounts.api.clerk_views.verified_session")
    def test_new_accounts_get_one_welcome_for_the_selected_signup_type(self, verify, profile):
        from django.core import mail

        route = "/api/v1/auth/clerk/link/"
        for business, subject in ((False, "Welcome to Mzansi"), (True, "Welcome to Mzansi for businesses")):
            email = f"welcome-{str(business).lower()}@example.test"
            verify.return_value = {"sub": f"welcome_{business}"}
            profile.return_value = ({"unsafe_metadata": {"mzansiBusinessSignup": business}}, email)
            with self.captureOnCommitCallbacks(execute=True):
                self.assertEqual(APIClient().post(route).status_code, 200)
                self.assertEqual(APIClient().post(route).status_code, 200)
            messages = [message for message in mail.outbox if email in message.to]
            self.assertEqual([message.subject for message in messages], [subject])
            html, mime_type = messages[0].alternatives[0]
            self.assertEqual(mime_type, "text/html")
            self.assertIn("mzansi<span", html)
            self.assertIn("/dashboard/business/" if business else "/directory/", html)

    @override_settings(CLERK_ISSUER="")
    def test_missing_issuer_reports_configuration_reference(self):
        response = APIClient().post("/api/v1/auth/clerk/link/", {}, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertIn("CLERK_CONFIG", response.data["error"]["message"])

    @override_settings(CLERK_ISSUER="https://different.example.test")
    @patch("apps.accounts.clerk_auth.clerk_keys")
    def test_issuer_mismatch_is_reported_without_a_key_fetch(self, keys):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer " + self.token())
        response = client.post("/api/v1/auth/clerk/link/", {}, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertIn("CLERK_ISSUER_MISMATCH", response.data["error"]["message"])
        keys.assert_not_called()

    @override_settings(CLERK_SECRET_KEY="sk_test_local_fixture")
    @patch("apps.accounts.clerk_auth.urlopen")
    def test_forbidden_lookup_logs_provider_code_without_response_details(self, lookup):
        from io import BytesIO
        from urllib.error import HTTPError

        from apps.accounts.clerk_auth import ClerkUnavailable, get_clerk_profile

        lookup.side_effect = HTTPError(
            "https://api.clerk.com/v1/users/user_clerk_account", 403, "Forbidden", {},
            BytesIO(b'{"errors":[{"code":"authorization_invalid","message":"private provider details"}]}'),
        )
        with self.assertLogs("apps.accounts.clerk_auth", level="WARNING") as logs:
            with self.assertRaisesMessage(ClerkUnavailable, "CLERK_API_FORBIDDEN"):
                get_clerk_profile("user_clerk_account")
        self.assertIn("authorization_invalid", logs.output[0])
        self.assertNotIn("private provider details", logs.output[0])
        self.assertNotIn("sk_test_local_fixture", logs.output[0])

    @patch("apps.accounts.api.clerk_views.get_clerk_profile")
    @patch("apps.accounts.api.clerk_views.verified_session")
    @patch("apps.accounts.api.clerk_views.ClerkLinkThrottle.get_rate", return_value="1/hour")
    def test_link_throttle_is_scoped_to_verified_subject(self, rate, verify, profile):
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        existing = User.objects.create_user(email="existing@example.test", password="Existing123!")
        profile.return_value = ({}, existing.email)
        route = "/api/v1/auth/clerk/link/"
        client = APIClient()
        verify.return_value = {"sub": "user_limit_a"}
        self.assertEqual(client.post(route, {}, format="json").status_code, 409)
        blocked = client.post(route, {}, format="json")
        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked["Retry-After"]), 0)
        self.assertEqual(profile.call_count, 1)

        verify.return_value = {"sub": "user_limit_b"}
        profile.return_value = ({}, "new@example.test")
        self.assertEqual(client.post(route, {}, format="json").status_code, 200)
        self.assertEqual(client.post(route, {}, format="json").status_code, 200)
        self.assertEqual(profile.call_count, 2)
