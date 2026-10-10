from django.apps import AppConfig


class APIConfig(AppConfig):
    default_auto_field = (
        "django.db.models.BigAutoField"
    )

    name = "apps.api"

    verbose_name = "Mzansi API"

    def ready(self):
        # Importing this module registers our
        # drf-spectacular extensions.
        from apps.api import schema  # noqa: F401