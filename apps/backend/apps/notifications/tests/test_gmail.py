from base64 import urlsafe_b64decode
from io import BytesIO
from json import loads
from unittest.mock import MagicMock, patch

from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.test import SimpleTestCase, override_settings

from apps.notifications.gmail import GmailEmailBackend


@override_settings(GMAIL_OAUTH_CLIENT_ID="client", GMAIL_OAUTH_CLIENT_SECRET="secret",
                   GMAIL_OAUTH_REFRESH_TOKEN="refresh", EMAIL_TIMEOUT=5)
class GmailEmailTests(SimpleTestCase):
    @patch("apps.notifications.gmail.build_opener")
    def test_delivers_encoded_email_with_oauth_token(self, build_opener):
        opener = build_opener.return_value
        token_response = BytesIO(b'{"access_token":"token"}')
        send_response = MagicMock()
        send_response.__enter__.return_value.status = 200
        opener.open.side_effect = [token_response, send_response]

        message = EmailMultiAlternatives("Welcome", "Welcome to Mzansi.",
                                         "Mzansi Marketplace <mzansimarketplace.admin@gmail.com>",
                                         ["customer@example.test"])
        message.attach_alternative("<h1>Welcome to Mzansi</h1>", "text/html")
        self.assertEqual(GmailEmailBackend().send_messages([message]), 1)
        token_request, message_request = [call.args[0] for call in opener.open.call_args_list]
        self.assertEqual(token_request.full_url, "https://oauth2.googleapis.com/token")
        self.assertEqual(message_request.full_url, "https://gmail.googleapis.com/gmail/v1/users/me/messages/send")
        self.assertEqual(message_request.get_header("Authorization"), "Bearer token")
        raw = urlsafe_b64decode(loads(message_request.data)["raw"])
        self.assertIn(b"From: Mzansi Marketplace <mzansimarketplace.admin@gmail.com>", raw)
        self.assertIn(b"To: customer@example.test", raw)
        self.assertIn(b"Content-Type: multipart/alternative", raw)
        self.assertIn(b"Content-Type: text/html", raw)

    @patch("apps.notifications.gmail.build_opener")
    def test_expired_refresh_token_has_safe_operator_message(self, build_opener):
        from urllib.error import HTTPError

        from apps.notifications.gmail import GmailDeliveryError

        build_opener.return_value.open.side_effect = HTTPError(
            "https://oauth2.googleapis.com/token", 400, "Bad Request", {},
            BytesIO(b'{"error":"invalid_grant","error_description":"private provider response"}'),
        )
        message = EmailMessage("Welcome", "Hello", "mzansimarketplace.admin@gmail.com", ["customer@example.test"])
        with self.assertRaisesMessage(GmailDeliveryError, "Gmail rejected the refresh token.") as failure:
            GmailEmailBackend().send_messages([message])
        self.assertNotIn("private provider response", str(failure.exception))
