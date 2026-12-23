from json import dumps
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ResendEmailBackend(BaseEmailBackend):
    """Send Django transactional email over HTTPS."""

    def send_messages(self, email_messages):
        sent = 0
        opener = build_opener(NoRedirect())
        for message in email_messages or []:
            if not message.recipients():
                continue
            payload = {
                "from": message.from_email,
                "to": message.to,
                "subject": message.subject,
                "text": message.body,
            }
            for content, mime_type in getattr(message, "alternatives", ()):
                if mime_type == "text/html":
                    payload["html"] = content
                    break
            if message.cc:
                payload["cc"] = message.cc
            if message.bcc:
                payload["bcc"] = message.bcc
            if message.reply_to:
                payload["reply_to"] = message.reply_to
            request = Request(
                "https://api.resend.com/emails",
                data=dumps(payload).encode(),
                headers={
                    "Authorization": "Bearer " + settings.RESEND_API_KEY,
                    "Content-Type": "application/json",
                    "User-Agent": "Mzansi transactional email",
                },
                method="POST",
            )
            try:
                with opener.open(request, timeout=settings.EMAIL_TIMEOUT) as response:
                    if response.status not in (200, 201, 202):
                        raise OSError("Resend did not accept the message.")
            except OSError:
                if not self.fail_silently:
                    raise
            else:
                sent += 1
        return sent
