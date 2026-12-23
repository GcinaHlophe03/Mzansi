from decimal import Decimal

from django.db import migrations


def set_premium_price(apps, schema_editor):
    plans = apps.get_model("subscriptions", "SubscriptionPlan")
    plans.objects.using(schema_editor.connection.alias).filter(
        code="DIRECTORY_PREMIUM",
    ).update(monthly_price=Decimal("299.00"))


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0005_directory_promotion_entitlements")]
    operations = [migrations.RunPython(set_premium_price, migrations.RunPython.noop)]
