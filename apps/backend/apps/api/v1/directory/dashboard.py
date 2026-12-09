from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category
from apps.stores.exceptions import StorePublicationBlocked
from apps.stores.models import DirectoryListing, Store
from apps.stores.services.store_service import activate_store
from apps.vendors.models import Vendor

from .views import owned_businesses


def review_queue():
    return Store.objects.filter(status=Store.Status.DRAFT, directory_submitted_at__isnull=False)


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
            "drafts": stores.filter(status=Store.Status.DRAFT, directory_submitted_at__isnull=True).count(),
            "submitted": stores.filter(status=Store.Status.DRAFT, directory_submitted_at__isnull=False).count(),
            "live": stores.filter(
                status=Store.Status.ACTIVE, vendor__status=Vendor.Status.ACTIVE,
                vendor__verification_status=Vendor.VerificationStatus.VERIFIED,
            ).count(),
            "listings": DirectoryListing.objects.filter(store__in=stores).count(),
        })


class StaffSummarySerializer(serializers.Serializer):
    submitted = serializers.IntegerField()
    live = serializers.IntegerField()
    categories = serializers.IntegerField()


class StaffSummary(APIView):
    permission_classes = [StaffDirectoryPermission]

    @extend_schema(responses=StaffSummarySerializer)
    def get(self, request):
        return Response({
            "submitted": review_queue().count(),
            "live": Store.objects.filter(
                status=Store.Status.ACTIVE, vendor__status=Vendor.Status.ACTIVE,
                vendor__verification_status=Vendor.VerificationStatus.VERIFIED,
            ).count(),
            "categories": Category.objects.filter(is_active=True).count(),
        })


class StaffReviewSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source="vendor.legal_name", read_only=True)
    vendor_ready = serializers.SerializerMethodField()
    admin_url = serializers.SerializerMethodField()

    class Meta:
        model = Store
        fields = [
            "id", "name", "vendor_name", "city", "province", "short_description",
            "description", "directory_submitted_at", "vendor_ready", "admin_url",
        ]

    def get_vendor_ready(self, store) -> bool:
        return (
            store.vendor.status == Vendor.Status.ACTIVE
            and store.vendor.verification_status == Vendor.VerificationStatus.VERIFIED
        )

    def get_admin_url(self, store) -> str:
        from django.urls import reverse

        return self.context["request"].build_absolute_uri(reverse("admin:stores_store_change", args=[store.pk]))


class StaffReviewList(generics.ListAPIView):
    permission_classes = [StaffDirectoryPermission]
    queryset = Store.objects.none()
    serializer_class = StaffReviewSerializer

    def get_queryset(self):
        return review_queue().select_related("vendor").order_by("directory_submitted_at", "pk")


class StaffPublish(generics.GenericAPIView):
    permission_classes = [StaffDirectoryPermission]
    queryset = Store.objects.none()
    serializer_class = StaffReviewSerializer

    @extend_schema(request=None, responses=StaffReviewSerializer)
    @transaction.atomic
    def post(self, request, pk):
        store = get_object_or_404(review_queue().select_for_update(), pk=pk)
        try:
            store = activate_store(store=store)
        except StorePublicationBlocked as exc:
            raise ValidationError({"store": str(exc)}) from exc
        return Response(self.get_serializer(store).data)
