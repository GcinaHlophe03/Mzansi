from django.db import migrations


def add_promotions(apps, schema_editor):
    plans = apps.get_model("subscriptions", "SubscriptionPlan")
    features = apps.get_model("subscriptions", "SubscriptionFeature")
    plan_features = apps.get_model("subscriptions", "PlanFeature")
    limits = apps.get_model("subscriptions", "SubscriptionLimit")
    plan_limits = apps.get_model("subscriptions", "PlanLimit")

    feature, _ = features.objects.get_or_create(
        key="custom_promotions", defaults={"name": "Business promotions"},
    )
    limit, _ = limits.objects.get_or_create(
        key="max_directory_promotions", defaults={"name": "Maximum saved promotions", "unit": "promotions"},
    )
    featured, _ = features.objects.get_or_create(
        key="featured_listings", defaults={"name": "Featured directory placement"},
    )
    plan_features.objects.update_or_create(
        plan=plans.objects.get(code="DIRECTORY_PREMIUM"), feature=featured, defaults={"enabled": True},
    )
    stock, _ = features.objects.get_or_create(
        key="directory_stock", defaults={"name": "Directory stock tracking"},
    )
    plan_features.objects.update_or_create(
        plan=plans.objects.get(code="DIRECTORY_PREMIUM"), feature=stock, defaults={"enabled": True},
    )
    for code, max_promotions in [("DIRECTORY_GROWTH", 3), ("DIRECTORY_PREMIUM", None)]:
        plan = plans.objects.get(code=code)
        plan_features.objects.update_or_create(plan=plan, feature=feature, defaults={"enabled": True})
        plan_limits.objects.get_or_create(plan=plan, limit=limit, defaults={"value": max_promotions})


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0004_directory_package_limits")]
    operations = [migrations.RunPython(add_promotions, migrations.RunPython.noop)]
