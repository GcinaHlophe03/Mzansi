from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field, extend_schema_view
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category
from apps.stores.exceptions import StorePublicationBlocked
from apps.stores.api.views import public_stores
from apps.stores.models import DirectoryListing, DirectoryReview, Store
from apps.stores.services.store_service import activate_store
from apps.vendor_onboarding.api.serializers import (
    SellerVerificationDocumentSerializer, VerificationDocumentDownloadSerializer,
)
from apps.vendor_onboarding.exceptions import VendorOnboardingPermissionDenied
from apps.vendor_onboarding.models import VendorVerificationDocument
from apps.vendor_onboarding.services.document_service import verification_document_download_url
from apps.vendors.models import Vendor, VendorMembership

from .email_updates import notify_application
from .hours import OperatingDaySerializer
from .views import owned_businesses


def review_queue():
    return Store.objects.filter(
        Q(directory_review_state=Store.DirectoryReviewState.SUBMITTED)
        | Q(
            status=Store.Status.DRAFT,
            directory_submitted_at__isnull=False,
            directory_review_state=Store.DirectoryReviewState.DRAFT,
        )
    )


def submitted_applications():
    return Store.objects.filter(
        Q(directory_submitted_at__isnull=False) | Q(directory_review_state=Store.DirectoryReviewState.SUBMITTED)
    )


reviewable_store_statuses = (Store.Status.DRAFT, Store.Status.ACTIVE)


class StaffDirectoryPermission(permissions.IsAdminUser):
    def has_permission(self, request, view):
        if not super().has_permission(request, view) or not request.user.is_active:
            return False
        permission = "stores.view_store" if request.method in permissions.SAFE_METHODS else "stores.change_store"
        return request.user.has_perm(permission)


class BusinessSummarySerializer(serializers.Serializer):
    stores = serializers.IntegerField()
    drafts = serializers.IntegerField()
    submitted = serializers.IntegerField()
    live = serializers.IntegerField()
    listings = serializers.IntegerField()


class BusinessSummary(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=BusinessSummarySerializer)
    def get(self, request):
        stores = owned_businesses(request.user)
        return Response({
            "stores": stores.count(),
            "drafts": stores.filter(status=Store.Status.DRAFT).exclude(pk__in=review_queue().values("pk")).count(),
            "submitted": stores.filter(pk__in=review_queue().values("pk")).count(),
            "live": public_stores().filter(pk__in=stores.values("pk")).count(),
            "listings": DirectoryListing.objects.filter(store__in=stores).count(),
        })


class StaffSummarySerializer(serializers.Serializer):
    submitted = serializers.IntegerField()
    live = serializers.IntegerField()
    categories = serializers.IntegerField()
    businesses = serializers.IntegerField()
    listings = serializers.IntegerField()


class StaffSummary(APIView):
    permission_classes = [StaffDirectoryPermission]

    @extend_schema(responses=StaffSummarySerializer)
    def get(self, request):
        return Response({
            "submitted": review_queue().count(),
            "live": public_stores().count(),
            "categories": Category.objects.filter(is_active=True).count(),
            "businesses": Store.objects.count(),
            "listings": DirectoryListing.objects.count(),
        })


class StaffReviewSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source="vendor.legal_name", read_only=True)
    vendor_ready = serializers.SerializerMethodField()
    admin_url = serializers.SerializerMethodField()

    class Meta:
        model = Store
        fields = [
            "id", "name", "vendor_name", "city", "province", "short_description",
            "description", "directory_submitted_at", "directory_review_state", "vendor_ready", "admin_url",
        ]

    def get_vendor_ready(self, store) -> bool:
        return (
            store.vendor.status == Vendor.Status.ACTIVE
            and store.vendor.verification_status == Vendor.VerificationStatus.VERIFIED
        )

    def get_admin_url(self, store) -> str:
        from django.urls import reverse

        return self.context["request"].build_absolute_uri(reverse("admin:stores_store_change", args=[store.pk]))


@method_decorator(never_cache, name="dispatch")
@extend_schema_view(get=extend_schema(parameters=[
    OpenApiParameter("state", str, enum=["SUBMITTED", "ALL", "APPROVED", "REJECTED", "CHANGES"], default="SUBMITTED"),
]))
class StaffReviewList(generics.ListAPIView):
    permission_classes = [StaffDirectoryPermission]
    queryset = Store.objects.none()
    serializer_class = StaffReviewSerializer

    def get_queryset(self):
        state = self.request.query_params.get("state", "SUBMITTED")
        if state == "SUBMITTED":
            queryset = review_queue()
        elif state == "ALL":
            queryset = submitted_applications()
        elif state in {"APPROVED", "REJECTED", "CHANGES"}:
            queryset = Store.objects.filter(directory_review_state=state)
        else:
            raise ValidationError({"state": "Choose all, submitted, approved, changes, or rejected."})
        return queryset.select_related("vendor").order_by(F("directory_submitted_at").desc(nulls_last=True), "pk")


class StaffPublish(generics.GenericAPIView):
    permission_classes = [StaffDirectoryPermission]
    queryset = Store.objects.none()
    serializer_class = StaffReviewSerializer

    @extend_schema(request=None, responses=StaffReviewSerializer)
    @transaction.atomic
    def post(self, request, pk):
        store = get_object_or_404(review_queue().filter(status__in=reviewable_store_statuses).select_for_update(), pk=pk)
        try:
            store = activate_store(store=store)
        except StorePublicationBlocked as exc:
            raise ValidationError({"store": str(exc)}) from exc
        store.directory_review_state = Store.DirectoryReviewState.APPROVED
        store.directory_review_note = ""
        store.directory_submitted_at = store.directory_submitted_at or timezone.now()
        store.save(update_fields=["directory_review_state", "directory_review_note", "directory_submitted_at", "updated_at"])
        DirectoryReview.objects.create(store=store, reviewer=request.user, decision=DirectoryReview.Decision.APPROVED)
        return Response(self.get_serializer(store).data)


class ReviewHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = DirectoryReview
        fields = ["decision", "note", "created_at"]


class StaffApplicationSerializer(StaffReviewSerializer):
    business_type = serializers.CharField(source="vendor.get_business_type_display", read_only=True)
    registration_number = serializers.CharField(source="vendor.registration_number", read_only=True, allow_null=True)
    category_name = serializers.CharField(source="category.name", read_only=True, allow_null=True)
    hours = OperatingDaySerializer(source="operating_hours", many=True, read_only=True)
    reviews = ReviewHistorySerializer(source="directory_reviews", many=True, read_only=True)
    can_decide = serializers.SerializerMethodField()
    verification_documents = serializers.SerializerMethodField()

    class Meta(StaffReviewSerializer.Meta):
        fields = StaffReviewSerializer.Meta.fields + [
            "business_type", "registration_number", "category_name", "street_address", "website_url",
            "support_email", "support_phone", "whatsapp_number", "hours", "logo", "banner", "reviews", "can_decide",
            "directory_authorized_at", "verification_documents",
        ]

    @extend_schema_field(SellerVerificationDocumentSerializer(many=True))
    def get_verification_documents(self, store):
        if not self.context["request"].user.has_perm("vendor_onboarding.view_vendorverificationdocument"):
            return []
        documents = VendorVerificationDocument.objects.filter(
            application__vendor_id=store.vendor_id, application__is_current=True,
        ).order_by("-created_at")
        return SellerVerificationDocumentSerializer(documents, many=True).data

    def get_can_decide(self, store) -> bool:
        return (
            self.context["request"].user.has_perm("stores.change_store")
            and store.status in reviewable_store_statuses
            and (
                store.directory_review_state == Store.DirectoryReviewState.SUBMITTED
                or (store.directory_review_state == Store.DirectoryReviewState.DRAFT
                    and store.status == Store.Status.DRAFT and store.directory_submitted_at is not None)
            )
        )


class StaffApplication(generics.RetrieveAPIView):
    permission_classes = [StaffDirectoryPermission]
    queryset = Store.objects.none()
    serializer_class = StaffApplicationSerializer

    def get_queryset(self):
        if not self.request.user.has_perm("vendors.view_vendor"):
            raise PermissionDenied("You need permission to view vendor details.")
        return submitted_applications().select_related(
            "vendor", "category",
        ).prefetch_related("directory_reviews", "operating_hours")


@method_decorator(never_cache, name="dispatch")
class StaffVerificationDownload(generics.GenericAPIView):
    permission_classes = [StaffDirectoryPermission]
    serializer_class = VerificationDocumentDownloadSerializer

    @extend_schema(responses=VerificationDocumentDownloadSerializer)
    def get(self, request, pk, document_id):
        if not request.user.has_perms(["vendors.view_vendor", "vendor_onboarding.view_vendorverificationdocument"]):
            raise PermissionDenied("You do not have permission to view verification documents.")
        store = get_object_or_404(submitted_applications(), pk=pk)
        document = get_object_or_404(
            VendorVerificationDocument, pk=document_id,
            application__vendor_id=store.vendor_id, application__is_current=True,
        )
        try:
            url = verification_document_download_url(document=document, user=request.user, expires=300, staff_review=True)
        except VendorOnboardingPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except ValueError as exc:
            raise ValidationError({"document": str(exc)}) from exc
        return Response({"url": url, "expires_in": 300})


class DirectoryDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=DirectoryReview.Decision.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=1000)

    def validate(self, data):
        if data["decision"] != DirectoryReview.Decision.APPROVED and not data.get("note"):
            raise serializers.ValidationError({"note": "Explain the decision so the owner knows what to do."})
        return data


class StaffDecision(generics.GenericAPIView):
    permission_classes = [StaffDirectoryPermission]
    queryset = Store.objects.none()
    serializer_class = StaffApplicationSerializer

    @extend_schema(request=DirectoryDecisionSerializer, responses=StaffApplicationSerializer)
    @transaction.atomic
    def post(self, request, pk):
        if not request.user.has_perm("vendors.view_vendor"):
            raise PermissionDenied("You need permission to view vendor details.")
        body = DirectoryDecisionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        store = get_object_or_404(review_queue().select_for_update(), pk=pk)
        if store.status not in reviewable_store_statuses:
            raise ValidationError({"store": "Resolve the store’s publication restriction before recording a decision."})
        vendor = Vendor.objects.select_for_update().get(pk=store.vendor_id)
        decision = body.validated_data["decision"]
        note = body.validated_data.get("note", "")
        if decision == DirectoryReview.Decision.APPROVED:
            if (
                vendor.status not in (Vendor.Status.ACTIVE, Vendor.Status.DRAFT)
                or vendor.verification_status == Vendor.VerificationStatus.REJECTED
            ):
                raise ValidationError({"store": "This vendor is restricted or has been rejected."})
            store.status = Store.Status.ACTIVE
            store.published_at = store.published_at or timezone.now()
        else:
            store.status = Store.Status.DRAFT
        store.directory_submitted_at = store.directory_submitted_at or timezone.now()
        store.directory_review_state = decision
        store.directory_review_note = note
        store.save(update_fields=[
            "directory_review_state", "directory_review_note", "directory_submitted_at", "status", "published_at", "updated_at",
        ])
        DirectoryReview.objects.create(store=store, reviewer=request.user, decision=decision, note=note)
        state = {
            DirectoryReview.Decision.APPROVED: "Your business was approved and published.",
            DirectoryReview.Decision.CHANGES: "Mzansi requested changes to your application.",
            DirectoryReview.Decision.REJECTED: "Your business application was declined.",
        }[decision]
        owners = VendorMembership.objects.filter(
            vendor=vendor, role=VendorMembership.Role.OWNER, status=VendorMembership.Status.ACTIVE,
        ).select_related("user")
        for membership in owners:
            notify_application(membership.user, store, "directory.application_reviewed", state, decision=decision)
        return Response(self.get_serializer(store).data)
