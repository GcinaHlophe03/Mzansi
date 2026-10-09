from apps.payments.providers.base import (
    BasePaymentGateway,
)


class FakePaymentGateway(
    BasePaymentGateway
):

    def create_checkout(
        self,
        *,
        payment,
        return_url,
        cancel_url,
    ):
        return {
            "provider_reference": (
                f"fake_{payment.id}"
            ),
            "checkout_url": (
                "http://localhost:5173/"
                f"fake-payment/{payment.id}"
            ),
        }

    def refund(
        self,
        *,
        payment,
        amount,
    ):
        return {
            "provider_reference": (
                f"fake_refund_"
                f"{payment.id}"
            ),
            "success": True,
        }