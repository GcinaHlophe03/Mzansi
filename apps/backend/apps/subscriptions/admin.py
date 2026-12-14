from django.contrib import admin

from .models import (
    PayfastMandate,
    PlanFeature,
    PlanLimit,
    SubscriptionEvent,
    SubscriptionFeature,
    SubscriptionLimit,
    SubscriptionPlan,
    VendorSubscription,
    VendorUsage,
)


class PlanFeatureInline(
    admin.TabularInline
):
    model = PlanFeature

    extra = 0


class PlanLimitInline(
    admin.TabularInline
):
    model = PlanLimit

    extra = 0


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(
    admin.ModelAdmin
):
    list_display = (
        "code",
        "name",
        "billing_model",
        "monthly_price",
        "annual_price",
        "commission_rate",
        "is_default",
        "is_active",
    )

    list_filter = (
        "billing_model",
        "is_default",
        "is_active",
        "is_public",
    )

    search_fields = (
        "code",
        "name",
    )

    inlines = [
        PlanFeatureInline,
        PlanLimitInline,
    ]


@admin.register(SubscriptionFeature)
class SubscriptionFeatureAdmin(
    admin.ModelAdmin
):
    list_display = (
        "key",
        "name",
        "is_active",
    )

    search_fields = (
        "key",
        "name",
    )


@admin.register(SubscriptionLimit)
class SubscriptionLimitAdmin(
    admin.ModelAdmin
):
    list_display = (
        "key",
        "name",
        "unit",
        "is_active",
    )

    search_fields = (
        "key",
        "name",
    )


@admin.register(VendorSubscription)
class VendorSubscriptionAdmin(
    admin.ModelAdmin
):
    list_display = (
        "vendor",
        "plan",
        "status",
        "billing_interval",
        "is_current",
        "starts_at",
    )

    list_filter = (
        "plan",
        "status",
        "billing_interval",
        "is_current",
    )

    search_fields = (
        "vendor__legal_name",
        "vendor__trading_name",
        "plan__name",
    )

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )


@admin.register(VendorUsage)
class VendorUsageAdmin(
    admin.ModelAdmin
):
    list_display = (
        "vendor",
        "metric_key",
        "quantity",
        "period_start",
        "period_end",
    )

    search_fields = (
        "vendor__legal_name",
        "metric_key",
    )


@admin.register(SubscriptionEvent)
class SubscriptionEventAdmin(
    admin.ModelAdmin
):
    list_display = (
        "subscription",
        "event_type",
        "actor",
        "created_at",
    )

    list_filter = (
        "event_type",
    )

    readonly_fields = (
        "id",
        "created_at",
    )
@admin.register(PayfastMandate)
class PayfastMandateAdmin(admin.ModelAdmin):
    list_display = ("id", "vendor", "plan", "amount", "sandbox", "created_at", "cancelled_at")
    list_filter = ("sandbox", "cancelled_at")
    search_fields = ("=id", "vendor__legal_name")
    readonly_fields = ("id", "vendor", "plan", "amount", "first_renewal", "sandbox", "subscription", "created_at", "cancelled_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
