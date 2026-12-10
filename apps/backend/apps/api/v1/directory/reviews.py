from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.functional import cached_property
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.reviews.models import Review
from apps.stores.api.views import public_stores
from apps.vendors.models import VendorMembership


class PublishedReviewSerializer(serializers.ModelSerializer):
    item = serializers.CharField(source="offering.title", read_only=True, allow_null=True)

    class Meta:
        model = Review
        fields = ["id", "item", "rating", "title", "body", "created_at", "is_verified_transaction"]
        read_only_fields = fields


class DirectoryReviewInput(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    body = serializers.CharField(max_length=2000)


class PublishedStoreReviews(generics.ListAPIView):
    queryset = Review.objects.none()
    serializer_class = PublishedReviewSerializer

    @cached_property
    def store(self):
        return get_object_or_404(public_stores(), slug=self.kwargs["slug"])

    def get_permissions(self):
        permission_class = permissions.AllowAny if self.request.method in permissions.SAFE_METHODS else permissions.IsAuthenticated
        return [permission_class()]

    def initial(self, request, *args, **kwargs):
        if request.method == "POST":
            self.throttle_scope = "directory_review"
        super().initial(request, *args, **kwargs)

    def get_queryset(self):
        return Review.objects.filter(
            Q(directory_store=self.store)
            | Q(offering__store=self.store, is_verified_transaction=True),
            status=Review.Status.PUBLISHED,
        ).select_related("offering").order_by("-created_at", "pk")

    @extend_schema(request=DirectoryReviewInput, responses={201: PublishedReviewSerializer})
    def post(self, request, slug):
        store = self.store
        if VendorMembership.objects.filter(
            vendor=store.vendor, user=request.user, status=VendorMembership.Status.ACTIVE,
        ).exists():
            raise PermissionDenied("You can’t review your own business.")
        data = DirectoryReviewInput(data=request.data)
        data.is_valid(raise_exception=True)
        review, created = Review.objects.get_or_create(
            directory_store=store, reviewer=request.user,
            defaults={**data.validated_data, "is_verified_transaction": False},
        )
        if not created:
            raise ValidationError({"detail": "You’ve already reviewed this business."})
        return Response(self.get_serializer(review).data, status=status.HTTP_201_CREATED)
