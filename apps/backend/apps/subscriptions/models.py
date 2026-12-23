import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.vendors.models import Vendor


class SubscriptionPlan(models.Model):
    """
    Commercial plan available to marketplace vendors.

    Examples could eventually include:

    Free
    Business
    Pro
    Enterprise

    Application logic must never rely on those names.
    """

    class BillingModel(models.TextChoices):
        FREE = (
            "FREE",
            "Free",
        )

        FLAT = (
            "FLAT",
            "Flat Subscription",
        )

        COMMISSION_ONLY = (
            "COMMISSION_ONLY",
            "Commission Only",
        )

        HYBRID = (
            "HYBRID",
            "Subscription + Commission",
        )

        CUSTOM = (
            "CUSTOM",
            "Custom Contract",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    code = models.CharField(
        max_length=50,
        unique=True,
    )

    name = models.CharField(
        max_length=100,
    )

    description = models.TextField(
        blank=True,
    )

    billing_model = models.CharField(
        max_length=30,
        choices=BillingModel.choices,
        default=BillingModel.FREE,
    )

    monthly_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    annual_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    currency = models.CharField(
        max_length=3,
        default="ZAR",
    )

    commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Percentage, e.g. 5.00 = 5%",
    )

    transaction_fee = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    trial_days = models.PositiveIntegerField(
        default=0,
    )

    is_active = models.BooleanField(
        default=True,
    )

    is_public = models.BooleanField(
        default=True,
    )

    is_default = models.BooleanField(
        default=False,
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "subscriptions_plan"

        ordering = [
            "sort_order",
            "monthly_price",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["is_default"],
                condition=Q(
                    is_default=True,
                ),
                name="unique_default_subscription_plan",
            ),

            models.CheckConstraint(
                condition=Q(
                    monthly_price__gte=0,
                ),
                name="plan_monthly_price_non_negative",
            ),

            models.CheckConstraint(
                condition=Q(
                    annual_price__gte=0,
                ),
                name="plan_annual_price_non_negative",
            ),

            models.CheckConstraint(
                condition=(
                    Q(commission_rate__gte=0)
                    & Q(commission_rate__lte=100)
                ),
                name="plan_commission_valid_percentage",
            ),

            models.CheckConstraint(
                condition=Q(
                    transaction_fee__gte=0,
                ),
                name="plan_transaction_fee_non_negative",
            ),
        ]

    def save(
        self,
        *args,
        **kwargs,
    ):
        self.code = (
            self.code.strip().upper()
        )

        self.currency = (
            self.currency.strip().upper()
        )

        super().save(
            *args,
            **kwargs,
        )

    def __str__(self):
        return self.name


class SubscriptionFeature(models.Model):
    """
    A capability that can be granted to a plan.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    key = models.SlugField(
        max_length=100,
        unique=True,
    )

    name = models.CharField(
        max_length=150,
    )

    description = models.TextField(
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "subscriptions_feature"

        ordering = [
            "name",
        ]

    def __str__(self):
        return self.name


class PlanFeature(models.Model):
    """
    Links a SubscriptionPlan to a capability.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.CASCADE,
        related_name="plan_features",
    )

    feature = models.ForeignKey(
        SubscriptionFeature,
        on_delete=models.CASCADE,
        related_name="plan_features",
    )

    enabled = models.BooleanField(
        default=True,
    )

    class Meta:
        db_table = "subscriptions_plan_feature"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "plan",
                    "feature",
                ],
                name="unique_plan_feature",
            ),
        ]

    def __str__(self):
        return (
            f"{self.plan.name}: "
            f"{self.feature.name}"
        )


class SubscriptionLimit(models.Model):
    """
    Definition of a measurable plan limit.

    Examples:
        max_stores
        max_products
        max_services
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    key = models.SlugField(
        max_length=100,
        unique=True,
    )

    name = models.CharField(
        max_length=150,
    )

    description = models.TextField(
        blank=True,
    )

    unit = models.CharField(
        max_length=50,
        default="count",
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "subscriptions_limit"

        ordering = [
            "name",
        ]

    def __str__(self):
        return self.name


class PlanLimit(models.Model):
    """
    Assigns a numeric limit to a plan.

    value = NULL means unlimited.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.CASCADE,
        related_name="plan_limits",
    )

    limit = models.ForeignKey(
        SubscriptionLimit,
        on_delete=models.CASCADE,
        related_name="plan_limits",
    )

    value = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text="Leave blank for unlimited.",
    )

    class Meta:
        db_table = "subscriptions_plan_limit"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "plan",
                    "limit",
                ],
                name="unique_plan_limit",
            ),
        ]

    def __str__(self):
        value = (
            "Unlimited"
            if self.value is None
            else self.value
        )

        return (
            f"{self.plan.name}: "
            f"{self.limit.name} = {value}"
        )


class VendorSubscription(models.Model):
    """
    Subscription history belonging to a Vendor.

    A vendor may have many historical subscription
    records but only one current subscription.
    """

    class Status(models.TextChoices):
        TRIAL = (
            "TRIAL",
            "Trial",
        )

        ACTIVE = (
            "ACTIVE",
            "Active",
        )

        PAST_DUE = (
            "PAST_DUE",
            "Past Due",
        )

        GRACE_PERIOD = (
            "GRACE_PERIOD",
            "Grace Period",
        )

        CANCELLED = (
            "CANCELLED",
            "Cancelled",
        )

        EXPIRED = (
            "EXPIRED",
            "Expired",
        )

        SUSPENDED = (
            "SUSPENDED",
            "Suspended",
        )

        SUPERSEDED = (
            "SUPERSEDED",
            "Superseded",
        )

    class BillingInterval(models.TextChoices):
        NONE = (
            "NONE",
            "None",
        )

        MONTHLY = (
            "MONTHLY",
            "Monthly",
        )

        ANNUAL = (
            "ANNUAL",
            "Annual",
        )

        CUSTOM = (
            "CUSTOM",
            "Custom",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="subscriptions",
    )

    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,
        related_name="vendor_subscriptions",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    billing_interval = models.CharField(
        max_length=20,
        choices=BillingInterval.choices,
        default=BillingInterval.NONE,
    )

    is_current = models.BooleanField(
        default=True,
    )

    starts_at = models.DateTimeField(
        default=timezone.now,
    )

    current_period_start = models.DateTimeField(
        null=True,
        blank=True,
    )

    current_period_end = models.DateTimeField(
        null=True,
        blank=True,
    )

    trial_ends_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    cancel_at_period_end = models.BooleanField(
        default=False,
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ended_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    provider_customer_reference = models.CharField(
        max_length=255,
        blank=True,
    )

    provider_subscription_reference = models.CharField(
        max_length=255,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "subscriptions_vendor_subscription"

        ordering = [
            "-created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["vendor"],
                condition=Q(
                    is_current=True,
                ),
                name="unique_current_subscription_per_vendor",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "vendor",
                    "is_current",
                ],
                name="vendor_current_sub_idx",
            ),

            models.Index(
                fields=[
                    "status",
                ],
                name="vendor_sub_status_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.vendor} - "
            f"{self.plan.name}"
        )


class VendorUsage(models.Model):
    """
    Tracks metered usage where a simple live count
    is not enough.

    Example:
        featured listings used this month.

    We will NOT use this as the source of truth for
    things such as number of stores or products.
    Those are counted from their real tables.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="usage_records",
    )

    metric_key = models.SlugField(
        max_length=100,
    )

    quantity = models.PositiveBigIntegerField(
        default=0,
    )

    period_start = models.DateField()

    period_end = models.DateField()

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "subscriptions_vendor_usage"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "vendor",
                    "metric_key",
                    "period_start",
                    "period_end",
                ],
                name="unique_vendor_usage_period",
            ),
        ]


class SubscriptionEvent(models.Model):
    """
    Audit history for important subscription changes.
    """

    class EventType(models.TextChoices):
        CREATED = (
            "CREATED",
            "Created",
        )

        PLAN_CHANGED = (
            "PLAN_CHANGED",
            "Plan Changed",
        )

        ACTIVATED = (
            "ACTIVATED",
            "Activated",
        )

        PAYMENT_FAILED = (
            "PAYMENT_FAILED",
            "Payment Failed",
        )

        GRACE_PERIOD_STARTED = (
            "GRACE_PERIOD_STARTED",
            "Grace Period Started",
        )

        CANCEL_SCHEDULED = (
            "CANCEL_SCHEDULED",
            "Cancellation Scheduled",
        )

        CANCELLED = (
            "CANCELLED",
            "Cancelled",
        )

        SUSPENDED = (
            "SUSPENDED",
            "Suspended",
        )

        RESUMED = (
            "RESUMED",
            "Resumed",
        )

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    subscription = models.ForeignKey(
        VendorSubscription,
        on_delete=models.CASCADE,
        related_name="events",
    )

    event_type = models.CharField(
        max_length=40,
        choices=EventType.choices,
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subscription_events",
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "subscriptions_event"

        ordering = [
            "-created_at",
        ]

    def __str__(self):
        return (
            f"{self.subscription} - "
            f"{self.event_type}"
        )

class PayfastMandate(models.Model):
    """Monthly terms frozen before sending an owner to hosted checkout."""

    eft_reference = models.CharField(max_length=16, unique=True, null=True, blank=True)
    eft_bank_id = models.CharField(max_length=80, unique=True, null=True, blank=True)
    eft_reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    eft_reviewed_at = models.DateTimeField(null=True, blank=True)
    eft_recipient = models.JSONField(default=dict, blank=True)
    paystack_checkout_url = models.URLField(max_length=512, blank=True, default="")
    paystack_plan = models.CharField(max_length=100, unique=True, null=True, blank=True)
    paystack_plan_id = models.PositiveBigIntegerField(null=True, blank=True)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT)
    subscription = models.OneToOneField(VendorSubscription, on_delete=models.PROTECT, null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    first_renewal = models.DateField()
    sandbox = models.BooleanField()
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [("review_eft", "Reconcile manual EFT payments")]
        constraints = [
            models.UniqueConstraint(
                fields=["vendor", "sandbox"], condition=Q(cancelled_at__isnull=True),
                name="one_open_payfast_mandate_per_mode",
            ),
        ]
