from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers

from apps.vendors.models import VendorMembership

from .views import owned_businesses


class TeamMemberSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.get_full_name")
    email = serializers.EmailField(source="user.email")

    class Meta:
        model = VendorMembership
        fields = ["id", "name", "email", "role", "status", "joined_at"]
        read_only_fields = fields


class OwnerTeam(generics.ListAPIView):
    queryset = VendorMembership.objects.none()
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TeamMemberSerializer

    def get_queryset(self):
        store = get_object_or_404(owned_businesses(self.request.user), pk=self.kwargs["pk"])
        return VendorMembership.objects.filter(vendor=store.vendor).exclude(
            status=VendorMembership.Status.REMOVED,
        ).select_related("user").order_by("created_at", "pk")
