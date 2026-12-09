from django.db import transaction
from django.db.models import Exists, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, serializers
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.stores.api.serializers import PublicStoreSerializer
from apps.stores.api.views import public_stores
from apps.stores.models import DirectoryPromotion, Store
from apps.subscriptions.constants import FeatureKeys
from apps.subscriptions.exceptions import PlanLimitNotConfigured
from apps.subscriptions.selectors.subscription_selectors import current_feature_assignments
from apps.subscriptions.services.entitlement_service import get_limit_value, has_feature

from .dashboard import StaffDirectoryPermission
from .views import owned_businesses


class PromotionEditorSerializer(serializers.ModelSerializer):
    class Meta:
        model = DirectoryPromotion
        fields = ["id", "title", "description", "is_visible", "starts_at", "ends_at"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        start = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        end = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"ends_at": "The end must be after the start."})
        return attrs


class PublicPromotionSerializer(PromotionEditorSerializer):
    store = PublicStoreSerializer(read_only=True)

    class Meta(PromotionEditorSerializer.Meta):
        fields = ["id", "title", "description", "ends_at", "store"]
        read_only_fields = fields


def published_promotions():
    now = timezone.now()
    entitled = current_feature_assignments(FeatureKeys.CUSTOM_PROMOTIONS, "store__vendor_id")
    return DirectoryPromotion.objects.filter(
        Q(managed_by_staff=True) | Exists(entitled), is_visible=True, store__in=public_stores().order_by(),
    ).filter(
        Q(starts_at__isnull=True) | Q(starts_at__lte=now),
        Q(ends_at__isnull=True) | Q(ends_at__gt=now),
    ).select_related("store__vendor", "store__category__parent")


class PublicPromotions(generics.ListAPIView):
    queryset = DirectoryPromotion.objects.none()
    permission_classes = [permissions.AllowAny]
    serializer_class = PublicPromotionSerializer

    def get_queryset(self):
        promos = published_promotions()
        slug = self.kwargs.get("slug")
        if slug:
            store = get_object_or_404(public_stores(), slug=slug)
            return promos.filter(store=store)
        return promos.filter(homepage_rank__isnull=False).order_by("homepage_rank", "-created_at", "pk")


class OwnerPromotionMixin:
    queryset = DirectoryPromotion.objects.none()
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PromotionEditorSerializer

    def get_store(self):
        return get_object_or_404(owned_businesses(self.request.user), pk=self.kwargs["store_id"])

    def get_queryset(self):
        return self.get_store().directory_promotions.filter(managed_by_staff=False)


class OwnerPromotions(OwnerPromotionMixin, generics.ListCreateAPIView):
    @transaction.atomic
    def perform_create(self, serializer):
        store = Store.objects.select_for_update(of=("self",)).get(pk=self.get_store().pk)
        if not has_feature(vendor=store.vendor, feature_key=FeatureKeys.CUSTOM_PROMOTIONS):
            raise PermissionDenied("Your current plan does not include promotions.")
        try:
            quota = get_limit_value(vendor=store.vendor, limit_key="max_directory_promotions")
        except PlanLimitNotConfigured:
            quota = 3
        if quota is not None and store.directory_promotions.count() >= quota:
            raise ValidationError(f"Your current plan allows {quota} saved promotions per business.")
        serializer.save(store=store)


class OwnerPromotionDetail(OwnerPromotionMixin, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def perform_update(self, serializer):
        store = serializer.instance.store
        if not has_feature(vendor=store.vendor, feature_key=FeatureKeys.CUSTOM_PROMOTIONS):
            raise PermissionDenied("Your current plan does not include promotions.")
        serializer.save()


class StaffPromotionSerializer(PromotionEditorSerializer):
    business = serializers.SlugRelatedField(source="store", slug_field="slug", queryset=public_stores())

    class Meta(PromotionEditorSerializer.Meta):
        fields = PromotionEditorSerializer.Meta.fields + ["business", "homepage_rank"]
        read_only_fields = ["id"]

    def validate_business(self, store):
        if self.instance and self.instance.store_id != store.pk:
            raise serializers.ValidationError("Create a separate promotion for a different business.")
        return store


class StaffPromotions(generics.ListCreateAPIView):
    permission_classes = [StaffDirectoryPermission]
    queryset = DirectoryPromotion.objects.select_related("store").all()
    serializer_class = StaffPromotionSerializer

    def perform_create(self, serializer):
        serializer.save(managed_by_staff=True)


class StaffPromotionDetail(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [StaffDirectoryPermission]
    queryset = StaffPromotions.queryset
    serializer_class = StaffPromotionSerializer
    http_method_names = ["get", "patch", "delete", "head", "options"]
