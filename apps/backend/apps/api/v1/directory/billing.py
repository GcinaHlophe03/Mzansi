import logging
from apps.payments.providers.paystack import PaystackError
from apps.subscriptions.services.paystack_billing import enroll, disable
from decimal import Decimal, InvalidOperation
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.payments.services.payment_service import get_gateway, missing_payfast_settings
from apps.stores.api.views import public_stores
from apps.stores.models import Store
from apps.subscriptions.models import PayfastMandate, SubscriptionEvent
from apps.subscriptions.selectors.subscription_selectors import get_current_subscription, subscription_in_other_payfast_mode
from apps.subscriptions.services.payfast_billing import (
    SA, billing_configuration_status, cancel_at_payfast, checkout_form, monthly_plans, next_month, record_charge,
)
from apps.vendors.models import Vendor

from apps.subscriptions.services.eft import recipient, reference as eft_reference
from .views import owned_businesses

logger = logging.getLogger(__name__)


class PlanSummary(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    description = serializers.CharField()
    monthly_price = serializers.DecimalField(max_digits=12, decimal_places=2)
    currency = serializers.CharField()


def methods():
    eft = bool(recipient())
    card = not (eft and settings.PAYFAST_SANDBOX) and billing_configuration_status() == "AVAILABLE"
    return {"eft_enabled": eft, "card_enabled": card}


class BusinessPlanOptions(serializers.Serializer):
    eft_enabled = serializers.BooleanField()
    card_enabled = serializers.BooleanField()
    provider = serializers.CharField()
    offers = PlanSummary(many=True)
    sandbox = serializers.BooleanField()
    availability = serializers.CharField()
    missing_settings = serializers.ListField(child=serializers.CharField())


class BusinessPlans(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = BusinessPlanOptions

    @extend_schema(responses=BusinessPlanOptions)
    def get(self, request):
        offers = list(monthly_plans())
        availability = plan_availability(offers)
        return Response(self.get_serializer({
            **methods(),
            "provider": "PAYSTACK" if settings.PAYSTACK_SECRET_KEY else "PAYFAST",
            "offers": offers, "sandbox": settings.PAYFAST_SANDBOX, "availability": availability,
            "missing_settings": missing_payfast_settings() if availability == "PAYFAST_CONFIGURATION_INCOMPLETE" else [],
        }).data, headers={"Cache-Control": "no-store"})


class BillingSummary(serializers.Serializer):
    eft_enabled = serializers.BooleanField()
    card_enabled = serializers.BooleanField()
    eft = serializers.JSONField(allow_null=True)
    manual = serializers.BooleanField()
    unpaid_payfast = serializers.JSONField(allow_null=True)
    declined_reference = serializers.CharField(allow_null=True)
    pending_id = serializers.UUIDField(allow_null=True)
    pending_plan = serializers.CharField(allow_null=True)
    can_resume = serializers.BooleanField()
    active_plan = serializers.CharField(allow_null=True)
    status = serializers.ChoiceField(choices=["FREE", "PENDING", "ACTIVE", "CANCELLED", "EXPIRED"])
    paid_through = serializers.DateTimeField(allow_null=True)
    can_cancel = serializers.BooleanField()
    offer = PlanSummary(allow_null=True)
    offers = PlanSummary(many=True)
    sandbox = serializers.BooleanField()
    availability = serializers.CharField()


class BillingRequest(serializers.Serializer):
    action = serializers.ChoiceField(choices=["CLOSE_UNPAID_PAYFAST", "EFT", "ENROL", "CANCEL_RENEWAL", "RESUME", "DISCARD_TEST"])
    pending_id = serializers.UUIDField(required=False)
    confirmed_unpaid = serializers.BooleanField(default=False)
    plan_code = serializers.CharField(required=False, max_length=100)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)


class HostedBillingForm(serializers.Serializer):
    url = serializers.URLField()
    method = serializers.CharField()
    fields = serializers.DictField(child=serializers.CharField())


class BillingResult(serializers.Serializer):
    checkout_form = HostedBillingForm(required=False)
    billing = BillingSummary(required=False)


def plan_availability(offers):
    status = "AVAILABLE" if recipient() else billing_configuration_status()
    return "NO_ELIGIBLE_PLANS" if status == "AVAILABLE" and not offers else status


def billing_summary(store):
    current = get_current_subscription(store.vendor)
    live_paid = bool(current and current.provider_subscription_reference and current.current_period_end
                     and current.current_period_end > timezone.now() and getattr(current, "payfastmandate", None)
                     and not current.payfastmandate.sandbox)
    show_live = bool(recipient() and settings.PAYFAST_SANDBOX and live_paid)
    if subscription_in_other_payfast_mode(current) and not show_live:
        current = None
    mandate = PayfastMandate.objects.filter(vendor_id=store.vendor_id, sandbox=settings.PAYFAST_SANDBOX).order_by("-created_at").first()
    transfer = PayfastMandate.objects.filter(
        vendor_id=store.vendor_id, eft_reference__isnull=False, cancelled_at__isnull=True,
    ).first()
    if show_live:
        mandate = current.payfastmandate
    elif transfer:
        mandate = transfer
    manual = bool(current and getattr(current, "payfastmandate", None) and current.payfastmandate.eft_reference)
    pending = mandate is not None and not mandate.subscription_id and not mandate.cancelled_at
    paid_through = current.current_period_end if current and current.provider_subscription_reference else None
    running = bool(mandate and mandate.subscription_id and not mandate.cancelled_at)
    active = paid_through and paid_through > timezone.now()
    state = "PENDING" if pending else "FREE"
    if paid_through and not pending:
        state = ("ACTIVE" if running or manual else "CANCELLED") if active else "EXPIRED"
    offers = []
    submitted = (
        store.status == Store.Status.DRAFT
        and store.directory_review_state == Store.DirectoryReviewState.SUBMITTED
        and store.vendor.status in (Vendor.Status.ACTIVE, Vendor.Status.DRAFT)
        and store.vendor.verification_status != Vendor.VerificationStatus.REJECTED
    )
    if pending or running or active:
        availability = "EXISTING_BILLING"
    elif not submitted and not public_stores().filter(pk=store.pk).exists():
        availability = "APPLICATION_REQUIRED"
    else:
        offers = list(monthly_plans())
        availability = plan_availability(offers)
    options = methods()
    live_card = PayfastMandate.objects.filter(
        vendor_id=store.vendor_id, sandbox=False, eft_reference__isnull=True, cancelled_at__isnull=True,
    ).select_related("plan").first()
    unpaid = None
    if (options["eft_enabled"] and live_card and not live_paid and not live_card.subscription_id
            and not live_card.paystack_plan and not active and not running and not transfer):
        unpaid = {"id": str(live_card.pk), "plan": live_card.plan.name,
                  "amount": str(live_card.amount), "date": live_card.created_at.astimezone(SA).date().isoformat()}
    if settings.PAYFAST_SANDBOX and (live_paid or live_card):
        options["eft_enabled"] = False
    if unpaid:
        offers = []
        availability = "UNFINISHED_PAYFAST"
    elif not options["eft_enabled"] and not options["card_enabled"] and offers:
        offers = []
        availability = "LIVE_BILLING_EXISTS"
    declined = None
    if offers and not pending:
        last_live = PayfastMandate.objects.filter(vendor_id=store.vendor_id, sandbox=False).order_by("-created_at").first()
        if last_live and last_live.eft_reference and last_live.cancelled_at and not last_live.subscription_id:
            declined = last_live.eft_reference
    return BillingSummary({
        "unpaid_payfast": unpaid, "declined_reference": declined,
        **options, "manual": manual,
        "eft": {
            "reference": transfer.eft_reference, "amount": str(transfer.amount),
            "recipient": transfer.eft_recipient if recipient() == transfer.eft_recipient else None,
        } if transfer else None,
        "pending_id": mandate.pk if pending else None,
        "pending_plan": f"{mandate.plan.name} · R{mandate.amount:.2f} per month" if pending else None,
        "can_resume": bool(pending and mandate.paystack_checkout_url and settings.PAYSTACK_SECRET_KEY
                           and billing_configuration_status() == "AVAILABLE"),
        "active_plan": current.plan.name if current and (active or not paid_through) else None,
        "status": state, "paid_through": paid_through, "offer": offers[0] if offers else None, "offers": offers, "can_cancel": running and not show_live,
        "sandbox": settings.PAYFAST_SANDBOX, "availability": availability,
    }).data


class OwnerBilling(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = BillingRequest

    @extend_schema(responses=BillingSummary)
    def get(self, request, pk):
        store = get_object_or_404(owned_businesses(request.user), pk=pk)
        return Response(billing_summary(store), headers={"Cache-Control": "private, no-store"})

    @extend_schema(responses=BillingResult)
    @transaction.atomic
    def post(self, request, pk):
        store = get_object_or_404(owned_businesses(request.user), pk=pk)
        Vendor.objects.select_for_update().get(pk=store.vendor_id)
        store.refresh_from_db()
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        choice = data.validated_data
        if choice["action"] == "CLOSE_UNPAID_PAYFAST":
            # The vendor lock above serializes this decision with record_charge.
            unpaid = billing_summary(store)["unpaid_payfast"]
            if not choice["confirmed_unpaid"] or not unpaid or unpaid["id"] != str(choice.get("pending_id")):
                raise ValidationError("Confirm the unfinished Payfast checkout or refresh billing.")
            closed = PayfastMandate.objects.filter(
                pk=choice["pending_id"], vendor_id=store.vendor_id, subscription__isnull=True,
                sandbox=False, cancelled_at__isnull=True, eft_reference__isnull=True, paystack_plan__isnull=True,
            ).update(cancelled_at=timezone.now())
            if not closed:
                raise ValidationError("Payment status changed. Refresh billing.")
            logger.info("Owner %s closed unpaid Payfast checkout %s", request.user.pk, choice["pending_id"])
            return Response({"billing": billing_summary(store)}, headers={"Cache-Control":"private, no-store"})
        if choice["action"] in ("RESUME", "DISCARD_TEST"):
            pending = get_object_or_404(
                PayfastMandate.objects.select_for_update(),
                pk=choice.get("pending_id"), vendor_id=store.vendor_id,
                sandbox=settings.PAYFAST_SANDBOX, cancelled_at__isnull=True,
                subscription__isnull=True,
            )
            if choice["action"] == "DISCARD_TEST":
                if not pending.sandbox:
                    raise ValidationError("Only test checkouts can be discarded.")
                pending.cancelled_at = timezone.now()
                pending.save(update_fields=["cancelled_at"])
                return Response({"billing": billing_summary(store)})
            if not billing_summary(store)["can_resume"] or not pending.paystack_checkout_url:
                raise ValidationError("This payment link is unavailable. Refresh billing status.")
            return Response({"checkout_form": {
                "url": pending.paystack_checkout_url, "method": "GET", "fields": {},
            }}, headers={"Cache-Control": "no-store"})
        if choice["action"] == "CANCEL_RENEWAL":
            mandate = get_object_or_404(
                PayfastMandate.objects.select_related("subscription"),
                vendor_id=store.vendor_id, cancelled_at__isnull=True,
                sandbox=settings.PAYFAST_SANDBOX, subscription__isnull=False,
            )
            try:
                token = mandate.subscription.provider_subscription_reference
                cancelled = disable(token) if mandate.paystack_plan else cancel_at_payfast(UUID(token))
            except (OSError, ValueError, PaystackError):
                cancelled = False
            if not cancelled:
                return Response({"detail": "The payment provider did not confirm cancellation. Check with support before retrying."}, status=503)
            now = timezone.now()
            mandate.cancelled_at = now
            mandate.save(update_fields=["cancelled_at"])
            subscription = mandate.subscription
            subscription.cancel_at_period_end = True
            subscription.cancelled_at = now
            subscription.save(update_fields=["cancel_at_period_end", "cancelled_at", "updated_at"])
            SubscriptionEvent.objects.create(
                subscription=subscription, actor=request.user,
                event_type=SubscriptionEvent.EventType.CANCEL_SCHEDULED,
            )
            return Response({"billing": billing_summary(store)})

        offer = monthly_plans().filter(code=choice.get("plan_code")).first()
        summary = billing_summary(store)
        is_eft = choice["action"] == "EFT"
        if not summary["eft_enabled" if is_eft else "card_enabled"]:
            raise ValidationError("This payment method is unavailable. Refresh billing.")
        if not offer or not summary["offers"] or PayfastMandate.objects.filter(
            vendor_id=store.vendor_id, cancelled_at__isnull=True, sandbox=False if is_eft else settings.PAYFAST_SANDBOX,
        ).exists():
            raise ValidationError("A new monthly checkout is currently unavailable for this business.")
        if choice.get("plan_code") != offer.code or choice.get("amount") != offer.monthly_price:
            raise ValidationError("The plan or price has changed. Refresh the billing page and review the offer.")
        today = timezone.now().astimezone(SA).date()
        mandate = PayfastMandate.objects.create(
            vendor_id=store.vendor_id, plan=offer, amount=offer.monthly_price,
            eft_reference=eft_reference() if is_eft else None,
            eft_recipient=recipient() if is_eft else {},
            sandbox=False if is_eft else settings.PAYFAST_SANDBOX, first_renewal=next_month(today, today.day),
        )
        if is_eft:
            return Response({"billing": billing_summary(store)}, headers={"Cache-Control": "private, no-store"})
        if settings.PAYSTACK_SECRET_KEY:
            try:
                return Response({"checkout_form": enroll(mandate, request.user.email)})
            except PaystackError:
                transaction.set_rollback(True)
                return Response({"detail": "Paystack checkout unavailable."}, status=503)
        return Response({"checkout_form": checkout_form(mandate, request.user.email)})


@csrf_exempt
@require_POST
def payfast_billing_notify(request):
    try:
        gateway = get_gateway("PAYFAST")
    except ValueError:
        return HttpResponse(status=503)
    if request.content_type != "application/x-www-form-urlencoded":
        return HttpResponse(status=415)
    fields = request.POST
    if any(len(values) != 1 for _, values in fields.lists()):
        return HttpResponse(status=400)
    encoded = gateway.verify_signature(fields)
    if encoded is None or fields.get("merchant_id") != gateway.merchant_id:
        return HttpResponse(status=400)
    try:
        mandate_id = UUID(fields["m_payment_id"])
        gross = Decimal(fields["amount_gross"])
        reference = fields["pf_payment_id"]
        state = fields["payment_status"]
    except (KeyError, ValueError, InvalidOperation):
        return HttpResponse(status=400)
    if not gross.is_finite() or not reference.isascii() or not reference.isdigit() or len(reference) > 100:
        return HttpResponse(status=400)
    if not PayfastMandate.objects.filter(pk=mandate_id, eft_reference__isnull=True, paystack_plan__isnull=True, sandbox=settings.PAYFAST_SANDBOX, amount=gross).exists():
        return HttpResponse(status=400)
    try:
        if not gateway.confirm_notification(encoded):
            return HttpResponse(status=400)
    except OSError:
        return HttpResponse(status=503)
    if state != "COMPLETE":
        return HttpResponse(status=200)
    try:
        token = str(UUID(fields["token"]))
        record_charge(mandate_id, reference, token, gross)
    except (KeyError, ValueError):
        logger.warning("Payfast business payment requires reconciliation, mandate %s and reference %s", mandate_id, reference)
        return HttpResponse(status=409)
    return HttpResponse(status=200)
