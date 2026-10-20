from django.apps import AppConfig


class DigitalGoodsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.digital_goods"
    verbose_name = "Digital Goods"

    def ready(self):
     from apps.digital_goods import signals  # noqa: F401