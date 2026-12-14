from django.contrib.auth import get_user_model
from django.db.models import Count, IntegerField, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce
from rest_framework import filters, generics, permissions, serializers

from apps.stores.models import DirectoryListing, Store
from apps.vendors.models import VendorMembership

User = get_user_model()


class StaffPeoplePermission(permissions.IsAdminUser):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.has_perm("accounts.view_user")


class StaffPersonSerializer(serializers.ModelSerializer):
    businesses = serializers.IntegerField()
    listings = serializers.IntegerField()

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "email_verified", "account_status",
                  "is_active", "is_staff", "date_joined", "businesses", "listings"]
        read_only_fields = fields


class StaffPeople(generics.ListAPIView):
    permission_classes = [StaffPeoplePermission]
    serializer_class = StaffPersonSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["email", "first_name", "last_name"]

    def get_queryset(self):
        stores = Store.objects.filter(
            vendor__memberships__role=VendorMembership.Role.OWNER,
            vendor__memberships__status=VendorMembership.Status.ACTIVE,
            vendor__memberships__user_id=OuterRef("pk"),
        ).order_by().values("vendor__memberships__user_id").annotate(total=Count("pk", distinct=True)).values("total")
        listings = DirectoryListing.objects.filter(
            store__vendor__memberships__user_id=OuterRef("pk"),
            store__vendor__memberships__role=VendorMembership.Role.OWNER,
            store__vendor__memberships__status=VendorMembership.Status.ACTIVE,
        ).order_by().values("store__vendor__memberships__user_id").annotate(total=Count("pk")).values("total")
        return User.objects.annotate(
            businesses=Coalesce(Subquery(stores, output_field=IntegerField()), Value(0)),
            listings=Coalesce(Subquery(listings, output_field=IntegerField()), Value(0)),
        ).order_by("-date_joined", "pk")
