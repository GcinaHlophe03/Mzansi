from datetime import date, datetime, time
from decimal import Decimal

from django.db.models import CharField, OuterRef, Subquery, Sum
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, serializers

from apps.payments.models import PaymentWebhookEvent
from apps.subscriptions.models import PayfastMandate
from apps.subscriptions.services.payfast_billing import SA, next_month


class FinancePermission(permissions.IsAdminUser):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.has_perm("payments.view_paymentwebhookevent")


class SubscriptionCharge(serializers.Serializer):
    provider = serializers.CharField()
    id = serializers.UUIDField()
    business = serializers.CharField()
    plan = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    payment_reference = serializers.SerializerMethodField()
    received_at = serializers.DateTimeField()

    def get_payment_reference(self, event) -> str:
        return event.provider_event_id.rsplit(":", 1)[-1]


class MonthlyLedger(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    month = serializers.CharField()
    mode = serializers.CharField()
    gross_received = serializers.DecimalField(max_digits=18, decimal_places=2)
    results = SubscriptionCharge(many=True)


class LedgerFilters(serializers.Serializer):
    month = serializers.RegexField(r"^[0-9]{4}-(0[1-9]|1[0-2])$", required=False)
    mode = serializers.ChoiceField(choices=["live", "sandbox"], default="live")


class StaffSubscriptionLedger(generics.GenericAPIView):
    permission_classes = [FinancePermission]
    serializer_class = SubscriptionCharge
    queryset = PaymentWebhookEvent.objects.none()

    @extend_schema(parameters=[
        OpenApiParameter("month", str, description="South African calendar month in YYYY-MM format."),
        OpenApiParameter("page", int, description="Page number within the ledger."),
        OpenApiParameter("mode", str, enum=["live", "sandbox"], default="live"),
    ], responses=MonthlyLedger)
    def get(self, request, *args, **kwargs):
        filters = LedgerFilters(data=request.query_params)
        filters.is_valid(raise_exception=True)
        options = filters.validated_data
        month = options.get("month") or timezone.now().astimezone(SA).strftime("%Y-%m")
        try:
            start = date.fromisoformat(month + "-01")
            end = next_month(start, 1)
        except ValueError as exc:
            raise serializers.ValidationError({"month": "Enter a valid reporting month."}) from exc

        mandate = PayfastMandate.objects.annotate(text_id=Cast("pk", CharField())).filter(
            text_id=OuterRef("mandate_reference"), sandbox=options["mode"] == "sandbox",
        )
        events = PaymentWebhookEvent.objects.filter(
            provider__in=["PAYFAST", "PAYSTACK", "EFT"], event_type="SUBSCRIPTION_COMPLETE", processed=True,
            received_at__gte=datetime.combine(start, time.min, SA),
            received_at__lt=datetime.combine(end, time.min, SA),
        ).annotate(
            mandate_reference=KeyTextTransform("mandate_id", "payload"),
            amount=Subquery(mandate.values("amount")[:1]),
            business=Subquery(mandate.values("vendor__legal_name")[:1]),
            plan=Subquery(mandate.values("plan__name")[:1]),
        ).filter(amount__isnull=False).order_by("-received_at", "pk")
        gross = events.aggregate(total=Sum("amount"))["total"]
        page = self.paginate_queryset(events)
        response = self.get_paginated_response(self.get_serializer(page, many=True).data)
        response.data.update({
            "month": month, "mode": options["mode"],
            "gross_received": format(gross or Decimal("0"), ".2f"),
        })
        response["Cache-Control"] = "private, no-store"
        return response
