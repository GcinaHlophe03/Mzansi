from django.db import migrations


def seed_directory_packages(apps, schema_editor):
    plans = apps.get_model("subscriptions", "SubscriptionPlan")
    limits = apps.get_model("subscriptions", "SubscriptionLimit")
    plan_limits = apps.get_model("subscriptions", "PlanLimit")
    limit, _ = limits.objects.get_or_create(
        key="max_directory_listings",
        defaults={"name": "Maximum directory items and services", "unit": "listings"},
    )

    packages = [
        ("DIRECTORY_BASIC", "Basic", "99.00", 5),
        ("DIRECTORY_GROWTH", "Growth", "199.00", 30),
        ("DIRECTORY_PREMIUM", "Premium", "0.00", None),
    ]
    free = plans.objects.filter(is_default=True).first()
    for code, name, price, count in packages:
        plan, _ = plans.objects.get_or_create(code=code, defaults={
            "name": name, "monthly_price": price, "billing_model": "FLAT", "currency": "ZAR",
            "is_active": False, "is_public": False,
        })
        plan_limits.objects.get_or_create(plan=plan, limit=limit, defaults={"value": count})
        if free:
            for inherited in plan_limits.objects.filter(plan=free):
                if inherited.limit_id != limit.pk:
                    plan_limits.objects.get_or_create(
                        plan=plan, limit_id=inherited.limit_id, defaults={"value": inherited.value},
                    )


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0003_payfast_mandate")]
    operations = [migrations.RunPython(seed_directory_packages, migrations.RunPython.noop)]
