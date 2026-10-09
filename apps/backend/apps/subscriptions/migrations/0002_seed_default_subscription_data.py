from django.db import migrations
from django.utils import timezone


FEATURES = {
    "physical_products": (
        "Physical Products",
        True,
    ),
    "services": (
        "Services",
        True,
    ),
    "bookings": (
        "Bookings",
        True,
    ),
    "rentals": (
        "Rentals",
        True,
    ),
    "digital_products": (
        "Digital Products",
        True,
    ),
    "advanced_analytics": (
        "Advanced Analytics",
        False,
    ),
    "bulk_import": (
        "Bulk Import",
        False,
    ),
    "custom_promotions": (
        "Custom Promotions",
        False,
    ),
    "api_access": (
        "API Access",
        False,
    ),
    "priority_support": (
        "Priority Support",
        False,
    ),
    "featured_listings": (
        "Featured Listings",
        False,
    ),
    "custom_storefront": (
        "Custom Storefront",
        False,
    ),
}


LIMITS = {
    "max_stores": (
        "Maximum Stores",
        1,
        "count",
    ),

    "max_products": (
        "Maximum Physical Products",
        20,
        "count",
    ),

    "max_services": (
        "Maximum Services",
        5,
        "count",
    ),

    "max_bookable_services": (
        "Maximum Bookable Services",
        5,
        "count",
    ),

    "max_rental_listings": (
        "Maximum Rental Listings",
        5,
        "count",
    ),

    "max_digital_products": (
        "Maximum Digital Products",
        5,
        "count",
    ),

    "max_staff_members": (
        "Maximum Staff Members",
        0,
        "count",
    ),

    "max_featured_listings_per_month": (
        "Featured Listings Per Month",
        0,
        "count",
    ),

    "max_storage_mb": (
        "Storage",
        500,
        "MB",
    ),
}


def seed_subscription_data(
    apps,
    schema_editor,
):
    SubscriptionPlan = apps.get_model(
        "subscriptions",
        "SubscriptionPlan",
    )

    SubscriptionFeature = apps.get_model(
        "subscriptions",
        "SubscriptionFeature",
    )

    PlanFeature = apps.get_model(
        "subscriptions",
        "PlanFeature",
    )

    SubscriptionLimit = apps.get_model(
        "subscriptions",
        "SubscriptionLimit",
    )

    PlanLimit = apps.get_model(
        "subscriptions",
        "PlanLimit",
    )

    VendorSubscription = apps.get_model(
        "subscriptions",
        "VendorSubscription",
    )

    Vendor = apps.get_model(
        "vendors",
        "Vendor",
    )

    free_plan, _ = (
        SubscriptionPlan.objects
        .update_or_create(
            code="FREE",
            defaults={
                "name": "Free",
                "description": (
                    "Default Mzansi Marketplace "
                    "vendor plan."
                ),
                "billing_model": "FREE",
                "monthly_price": 0,
                "annual_price": 0,
                "currency": "ZAR",
                "commission_rate": 0,
                "transaction_fee": 0,
                "trial_days": 0,
                "is_active": True,
                "is_public": True,
                "is_default": True,
                "sort_order": 0,
            },
        )
    )

    for key, (
        name,
        enabled,
    ) in FEATURES.items():

        feature, _ = (
            SubscriptionFeature.objects
            .update_or_create(
                key=key,
                defaults={
                    "name": name,
                    "is_active": True,
                },
            )
        )

        PlanFeature.objects.update_or_create(
            plan=free_plan,
            feature=feature,
            defaults={
                "enabled": enabled,
            },
        )

    for key, (
        name,
        value,
        unit,
    ) in LIMITS.items():

        limit_definition, _ = (
            SubscriptionLimit.objects
            .update_or_create(
                key=key,
                defaults={
                    "name": name,
                    "unit": unit,
                    "is_active": True,
                },
            )
        )

        PlanLimit.objects.update_or_create(
            plan=free_plan,
            limit=limit_definition,
            defaults={
                "value": value,
            },
        )

    # Backfill vendors created before Stage 6.

    for vendor in Vendor.objects.all():

        exists = (
            VendorSubscription.objects
            .filter(
                vendor=vendor,
                is_current=True,
            )
            .exists()
        )

        if not exists:
            VendorSubscription.objects.create(
                vendor=vendor,
                plan=free_plan,
                status="ACTIVE",
                billing_interval="NONE",
                is_current=True,
                starts_at=timezone.now(),
            )


class Migration(migrations.Migration):

    dependencies = [
        (
            "subscriptions",
            "0001_initial",
        ),
    ]

    operations = [
        migrations.RunPython(
            seed_subscription_data,
            migrations.RunPython.noop,
        ),
    ]