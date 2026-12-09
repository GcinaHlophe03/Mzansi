from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers

from apps.reviews.models import Review
from apps.stores.api.views import public_stores


class PublishedReviewSerializer(serializers.ModelSerializer):
    item = serializers.CharField(source="offering.title", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "item", "rating", "title", "body", "created_at"]
        read_only_fields = fields


class PublishedStoreReviews(generics.ListAPIView):
    queryset = Review.objects.none()
    permission_classes = [permissions.AllowAny]
    serializer_class = PublishedReviewSerializer

    def get_queryset(self):
        store = get_object_or_404(public_stores(), slug=self.kwargs["slug"])
        return Review.objects.filter(
            offering__store=store, status=Review.Status.PUBLISHED, is_verified_transaction=True,
        ).select_related("offering").order_by("-created_at", "pk")
