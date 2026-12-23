from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.moderation.models import ModerationAction, ModerationCase, Report
from apps.moderation.services.moderation_service import apply_moderation_action, open_moderation_case
from apps.stores.api.views import public_stores


class SubmitStoreReportSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(choices=Report.Reason.choices)
    description = serializers.CharField(max_length=2000, required=False, allow_blank=True)

    def validate(self, data):
        if data["reason"] == Report.Reason.OTHER and not data.get("description"):
            raise serializers.ValidationError({"description": "Describe what you want us to review."})
        return data


class SubmitStoreReport(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SubmitStoreReportSerializer
    throttle_scope = "directory_report"

    @extend_schema(responses={204: None})
    @transaction.atomic
    def post(self, request, slug):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        store = get_object_or_404(public_stores(), slug=slug)
        get_user_model().objects.select_for_update(no_key=True).only("pk").get(pk=request.user.pk)
        pending = Report.objects.filter(
            reporter=request.user, target_type=Report.TargetType.STORE, target_id=store.pk,
            status__in=[Report.Status.OPEN, Report.Status.UNDER_REVIEW],
        )
        if not pending.exists():
            Report.objects.create(
                reporter=request.user, target_type=Report.TargetType.STORE, target_id=store.pk,
                target_snapshot={"name": store.name, "slug": store.slug},
                **serializer.validated_data,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffReportPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated or not user.is_staff:
            return False
        if request.method in permissions.SAFE_METHODS:
            return user.has_perm("moderation.view_report")
        return user.has_perms([
            "moderation.view_report", "moderation.change_report",
            "moderation.add_moderationcase", "moderation.change_moderationcase",
            "moderation.add_moderationaction",
        ])


class StaffStoreReportSerializer(serializers.ModelSerializer):
    store_name = serializers.CharField(source="target_snapshot.name", default="")
    store_slug = serializers.CharField(source="target_snapshot.slug", default="")
    decision_note = serializers.CharField(source="case.resolution_note", default="")
    reason_label = serializers.CharField(source="get_reason_display")

    class Meta:
        model = Report
        fields = ["id", "store_name", "store_slug", "reason_label", "description", "status", "decision_note", "created_at"]
        read_only_fields = fields


@extend_schema_view(list=extend_schema(parameters=[
    OpenApiParameter("status", str, enum=list(Report.Status.values)),
]))
class StaffStoreReports(generics.ListAPIView):
    permission_classes = [StaffReportPermission]
    serializer_class = StaffStoreReportSerializer

    def get_queryset(self):
        state = self.request.query_params.get("status")
        if state is not None and state not in Report.Status.values:
            raise ValidationError({"status": "Choose a valid report status."})
        reports = Report.objects.filter(target_type=Report.TargetType.STORE).select_related("case").order_by("-created_at", "-pk")
        return reports.filter(status=state) if state else reports


class StaffReportDecisionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["INVESTIGATE", "DISMISS", "RESOLVE", "HIDE"])
    note = serializers.CharField(max_length=2000, required=False, allow_blank=True)

    def validate(self, data):
        if data["action"] != "INVESTIGATE" and not data.get("note"):
            raise serializers.ValidationError({"note": "Enter a reason for the decision."})
        return data


class StaffStoreReportDecision(generics.GenericAPIView):
    permission_classes = [StaffReportPermission]
    serializer_class = StaffReportDecisionSerializer

    @extend_schema(responses=StaffStoreReportSerializer)
    @transaction.atomic
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        decision = serializer.validated_data["action"]
        note = serializer.validated_data.get("note", "")
        if decision == "HIDE" and not request.user.has_perm("stores.change_store"):
            raise PermissionDenied("You need permission to change store publication.")
        report = get_object_or_404(Report.objects.select_for_update(), pk=pk, target_type=Report.TargetType.STORE)
        if report.status not in [Report.Status.OPEN, Report.Status.UNDER_REVIEW]:
            raise ValidationError("This report already has a final decision.")
        case = open_moderation_case(report=report, assigned_to=request.user)
        if decision != "INVESTIGATE":
            action = ModerationAction.ActionType.HIDE_STORE if decision == "HIDE" else ModerationAction.ActionType.NO_ACTION
            try:
                apply_moderation_action(case=case, actor=request.user, action_type=action, reason=note)
            except ValueError as exc:
                raise ValidationError(str(exc)) from exc
            case.status = ModerationCase.Status.RESOLVED
            case.resolution_note = note
            case.save(update_fields=["status", "resolution_note", "updated_at"])
            report.status = Report.Status.DISMISSED if decision == "DISMISS" else Report.Status.RESOLVED
            report.save(update_fields=["status"])
        return Response(StaffStoreReportSerializer(report).data)
