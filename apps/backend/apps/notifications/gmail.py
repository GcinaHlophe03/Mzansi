from base64 import urlsafe_b64encode
from json import dumps, load
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

from .resend import NoRedirect


class GmailDeliveryError(OSError):
    """An operator-facing error with no provider response body or secrets."""


def oauth_failure(error):
    try:
        code = load(error).get("error")
    except (OSError, ValueError, AttributeError):
        code = None
    messages = {
        "invalid_grant": "Gmail rejected the refresh token. Reauthorize the mailbox and replace the refresh token in Render.",
        "invalid_client": "Google rejected the OAuth client. Check the client ID and secret in Render.",
    }
    return messages.get(code, f"Google OAuth rejected the request (HTTP {error.code}).")


class GmailEmailBackend(BaseEmailBackend):
    """Deliver Django email over HTTPS using the authorised Gmail mailbox."""

    def send_messages(self, email_messages):
        messages = [message for message in email_messages or [] if message.recipients()]
        if not messages:
            return 0
        opener = build_opener(NoRedirect())
        token_request = Request(
            "https://oauth2.googleapis.com/token",
            data=urlencode({
                "client_id": settings.GMAIL_OAUTH_CLIENT_ID,
                "client_secret": settings.GMAIL_OAUTH_CLIENT_SECRET,
                "refresh_token": settings.GMAIL_OAUTH_REFRESH_TOKEN,
                "grant_type": "refresh_token",
            }).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with opener.open(token_request, timeout=settings.EMAIL_TIMEOUT) as response:
                token = load(response)["access_token"]
        except HTTPError as error:
            if self.fail_silently:
                return 0
            raise GmailDeliveryError(oauth_failure(error)) from None
        except (OSError, ValueError, KeyError):
            if self.fail_silently:
                return 0
            raise GmailDeliveryError("Could not complete Gmail authorization over HTTPS. Check connectivity to oauth2.googleapis.com.") from None

        sent = 0
        for message in messages:
            send_request = Request(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                data=dumps({"raw": urlsafe_b64encode(message.message().as_bytes()).decode()}).encode(),
                headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
            )
            try:
                with opener.open(send_request, timeout=settings.EMAIL_TIMEOUT) as response:
                    if response.status != 200:
                        raise OSError("Unexpected Gmail response.")
            except HTTPError as error:
                if not self.fail_silently:
                    hint = " Check that Gmail API is enabled and that the refresh token grants gmail.send." if error.code in (401, 403) else ""
                    raise GmailDeliveryError(f"Gmail rejected the send request (HTTP {error.code}).{hint}") from None
            except OSError:
                if not self.fail_silently:
                    raise GmailDeliveryError("Gmail send did not complete over HTTPS. Check connectivity to gmail.googleapis.com.") from None
            else:
                sent += 1
        return sent
