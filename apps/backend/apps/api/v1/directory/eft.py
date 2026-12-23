from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response

from apps.subscriptions.models import PayfastMandate
from apps.subscriptions.services.eft import recipient
from apps.subscriptions.services.payfast_billing import SA, next_month, record_charge
from apps.vendors.models import Vendor


class Reconcile(permissions.IsAdminUser):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.has_perm("subscriptions.review_eft")


class Transfer(serializers.ModelSerializer):
    business = serializers.CharField(source="vendor.legal_name")
    plan = serializers.CharField(source="plan.name")

    class Meta:
        model = PayfastMandate
        fields = ("id", "business", "plan", "amount", "eft_reference", "created_at")


class Decision(serializers.Serializer):
    action = serializers.ChoiceField(choices=["APPROVE", "REJECT"])
    reference = serializers.CharField(max_length=16)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    bank_id = serializers.RegexField(r"^[A-Za-z0-9][A-Za-z0-9._/-]{2,79}$", required=False)


class PendingTransfers(generics.ListAPIView):
    permission_classes = [Reconcile]
    serializer_class = Transfer
    queryset = PayfastMandate.objects.filter(
        sandbox=False, eft_reference__isnull=False, cancelled_at__isnull=True, subscription__isnull=True,
    ).select_related("vendor", "plan").order_by("created_at", "pk")

    def list(self, *args, **kwargs):
        result = super().list(*args, **kwargs)
        result.data["eft_enabled"] = bool(recipient())
        result["Cache-Control"] = "private, no-store"
        return result


class ReviewTransfer(generics.GenericAPIView):
    permission_classes = [Reconcile]
    serializer_class = Decision

    @extend_schema(responses={200: Transfer})
    @transaction.atomic
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        pending = PendingTransfers.queryset
        vendor_id = get_object_or_404(pending, pk=pk).vendor_id
        Vendor.objects.select_for_update().get(pk=vendor_id)
        item = get_object_or_404(pending.select_for_update(of=("self",)), pk=pk)
        if data["reference"].upper() != item.eft_reference:
            raise serializers.ValidationError({"reference": "Check the transfer reference."})
        now = timezone.now()
        item.eft_reviewed_by = request.user
        item.eft_reviewed_at = now
        if data["action"] == "APPROVE":
            if not recipient():
                raise serializers.ValidationError("EFT is disabled.")
            if data.get("amount") != item.amount or not data.get("bank_id"):
                raise serializers.ValidationError({"amount": "Enter the exact cleared amount and bank transaction ID."})
            item.eft_bank_id = data["bank_id"].upper()
            today = now.astimezone(SA).date()
            item.first_renewal = next_month(today, today.day)
            try:
                with transaction.atomic():
                    item.save()
            except IntegrityError as exc:
                raise serializers.ValidationError({"bank_id": "This bank transaction is already recorded."}) from exc
            try:
                record_charge(item.pk, item.eft_reference, item.eft_reference, item.amount)
            except ValueError as exc:
                raise serializers.ValidationError("The membership requires manual review. No approval was saved.") from exc
        # A manual transfer is closed after a decision. It cannot auto-renew.
        item.cancelled_at = now
        item.save(update_fields=["cancelled_at", "eft_reviewed_at", "eft_reviewed_by"])
        return Response(Transfer(item).data)
