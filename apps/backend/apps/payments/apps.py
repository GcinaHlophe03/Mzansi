from django.apps import AppConfig


class PaymentsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.payments"
    verbose_name = "Payments"

    def ready(self):
        from django.db.models.signals import post_migrate

        post_migrate.connect(check_paystack, sender=self)


def check_paystack(**kwargs):
    """Run a best-effort deployment diagnostic after Render runs migrate."""
    import os
    from django.conf import settings
    from apps.payments.providers.paystack import PaystackGateway, PaystackError, available
    from apps.subscriptions.services.payfast_billing import monthly_plans

    if not os.environ.get("RENDER") or not settings.PAYSTACK_SECRET_KEY:
        return
    if not settings.PAYSTACK_SECRET_KEY.startswith("sk_test_"):
        print("Paystack test probe skipped. Expected a test key.", flush=True)
        return
    try:
        PaystackGateway().request("plan?perPage=1")
    except PaystackError:
        print("Paystack test API check failed.", flush=True)
        return
    if not available():
        print("Paystack test key accepted. Checkout blocked by live billing mode.", flush=True)
        return
    prices = sorted(str(price) for price in monthly_plans().values_list("monthly_price", flat=True))
    print("Paystack test key accepted. Monthly ZAR offers:", prices, flush=True)
