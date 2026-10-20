from django.apps import AppConfig


class VendorOnboardingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"

    name = "apps.vendor_onboarding"

    verbose_name = "Vendor Onboarding & Compliance"

    def ready(self):
     from apps.vendor_onboarding import signals  # noqa: F401