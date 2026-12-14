from django.db import migrations


def activate_directory_plans(apps, schema_editor):
    plan = apps.get_model("subscriptions", "SubscriptionPlan")
    plan.objects.using(schema_editor.connection.alias).filter(
        code__in=["DIRECTORY_BASIC", "DIRECTORY_GROWTH", "DIRECTORY_PREMIUM"],
    ).update(is_active=True, is_public=True)


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0006_directory_premium_price")]
    operations = [migrations.RunPython(activate_directory_plans, migrations.RunPython.noop)]
