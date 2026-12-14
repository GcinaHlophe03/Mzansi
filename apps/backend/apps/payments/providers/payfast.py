from hashlib import md5
from hmac import compare_digest
from urllib.parse import quote_plus
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.urls import reverse

from .base import BasePaymentGateway


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def encode_fields(fields):
    # PHP urlencode encodes tildes, unlike Python's quote_plus.
    return "&".join(
        f"{quote_plus(name)}={quote_plus(value)}".replace("~", "%7E")
        for name, value in fields
    )


def signature(encoded_fields):
    passphrase = encode_fields([("passphrase", settings.PAYFAST_PASSPHRASE)])
    # Payfast's hosted checkout and ITN protocol require MD5.
    return md5(f"{encoded_fields}&{passphrase}".encode(), usedforsecurity=False).hexdigest()


class PayfastGateway(BasePaymentGateway):
    @property
    def merchant_id(self):
        return settings.PAYFAST_MERCHANT_ID

    @property
    def origin(self):
        if settings.PAYFAST_SANDBOX:
            return "https://sandbox.payfast.co.za"
        return "https://www.payfast.co.za"

    def create_checkout(self, *, payment, return_url, cancel_url):
        if payment.currency != "ZAR" or payment.amount <= 0:
            raise ValueError("Payfast requires a positive amount in ZAR.")
        return {"provider_reference": "", "checkout_url": ""}

    def checkout_form(self, payment):
        return_url = (
            f"{settings.WEB_URL.rstrip('/')}/checkout/{payment.order.checkout_session.id}"
        )
        fields = {
            "merchant_id": self.merchant_id,
            "merchant_key": settings.PAYFAST_MERCHANT_KEY,
            "return_url": return_url,
            "cancel_url": return_url,
            "notify_url": settings.PUBLIC_API_URL.rstrip("/") + reverse("v1:payfast-notify"),
            "m_payment_id": str(payment.pk),
            "amount": format(payment.amount, ".2f"),
            "item_name": f"Mzansi order {payment.order.order_number}",
        }
        fields["signature"] = signature(encode_fields(fields.items()))
        return {"url": f"{self.origin}/eng/process", "method": "POST", "fields": fields}

    def verify_signature(self, fields):
        pairs = list(fields.items())
        if not pairs or pairs[-1][0] != "signature":
            return None
        encoded = encode_fields(pairs[:-1])
        if not compare_digest(signature(encoded).encode(), pairs[-1][1].encode()):
            return None
        return encoded

    def confirm_notification(self, encoded):
        request = Request(
            f"{self.origin}/eng/query/validate",
            data=encoded.encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            return response.read(32) == b"VALID"

    def refund(self, *, payment, amount):
        raise ValueError("Payfast refunds require provider reconciliation.")
