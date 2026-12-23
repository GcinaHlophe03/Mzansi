import json
from http.client import HTTPSConnection, HTTPException

from django.conf import settings

from .base import BasePaymentGateway


def available():
    prefix = "sk_test_" if settings.PAYFAST_SANDBOX else "sk_live_"
    return settings.PAYSTACK_SECRET_KEY.startswith(prefix)


class PaystackError(Exception):
    pass


class PaystackGateway(BasePaymentGateway):
    def request(self, path, payload=None):
        if not available() and not (path == "plan?perPage=1" and payload is None and settings.PAYSTACK_SECRET_KEY.startswith("sk_test_")):
            raise PaystackError()
        connection = HTTPSConnection("api.paystack.co", timeout=10)
        try:
            connection.request(
                "POST" if payload else "GET", "/" + path,
                body=json.dumps(payload) if payload else None,
                headers={
                    "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
                    "Content-Type": "application/json",
                },
            )
            response = connection.getresponse()
            if response.status not in (200, 201):
                raise PaystackError()
            result = json.loads(response.read())
            if path == "subscription/disable" and isinstance(result, dict) and result.get("status") is True:
                return {}
            if (not isinstance(result, dict) or result.get("status") is not True
                    or not isinstance(result.get("data"), (dict, list))):
                raise PaystackError()
            return result["data"]
        except (OSError, HTTPException, ValueError) as exc:
            raise PaystackError() from exc
        finally:
            connection.close()

    def create_checkout(self, *, payment, return_url, cancel_url):
        if payment.currency != "ZAR" or payment.amount <= 0:
            raise ValueError("Paystack requires a positive ZAR total.")
        reference = str(payment.pk)
        payload = {
            "reference": reference,
            "email": payment.order.customer.email,
            "amount": int(payment.amount * 100),
            "currency": payment.currency,
        }
        if settings.PAYSTACK_CALLBACK_URL:
            payload["callback_url"] = settings.PAYSTACK_CALLBACK_URL
        return self.initialize(payload)

    def initialize(self, payload):
        reference = payload["reference"]
        data = self.request("transaction/initialize", payload)
        if not isinstance(data, dict):
            raise PaystackError()
        url = data.get("authorization_url")
        if (data.get("reference") != reference or not isinstance(url, str)
                or not url.startswith("https://checkout.paystack.com/")
                or len(url) > 200):
            raise PaystackError()
        return {"provider_reference": reference, "checkout_url": url}

    def refund(self, *, payment, amount):
        raise NotImplementedError("Paystack refunds are not enabled.")
