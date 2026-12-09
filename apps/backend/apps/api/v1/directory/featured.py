from django.db.models import F
from rest_framework import generics, serializers

from apps.stores.api.views import premium_stores
from apps.stores.models import Store

from .dashboard import StaffDirectoryPermission


class FeaturedPlacementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Store
        fields = ["id", "name", "city", "feature_priority"]
        read_only_fields = ["id", "name", "city"]

    def update(self, instance, validated_data):
        if "feature_priority" in validated_data:
            instance.feature_priority = validated_data["feature_priority"]
            instance.save(update_fields=["feature_priority", "updated_at"])
        return instance


class StaffFeaturedList(generics.ListAPIView):
    permission_classes = [StaffDirectoryPermission]
    serializer_class = FeaturedPlacementSerializer

    def get_queryset(self):
        return premium_stores().filter(premium=True).order_by(F("feature_priority").asc(nulls_last=True), "name", "pk")


class StaffFeaturedDetail(generics.UpdateAPIView):
    permission_classes = [StaffDirectoryPermission]
    serializer_class = FeaturedPlacementSerializer
    http_method_names = ["patch", "options"]

    def get_queryset(self):
        return premium_stores().filter(premium=True)
