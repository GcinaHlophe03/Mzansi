from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.response import Response

from apps.saved_items.models import SavedDirectoryListing
from apps.stores.api.serializers import PublicStoreSerializer
from apps.stores.api.views import public_stores
from apps.stores.models import DirectoryListing

from .views import PublicListingSerializer


class SavedListingSerializer(PublicListingSerializer):
    store = PublicStoreSerializer(read_only=True)

    class Meta(PublicListingSerializer.Meta):
        fields = PublicListingSerializer.Meta.fields + ["store"]


def visible_listings():
    return DirectoryListing.objects.filter(
        is_visible=True, store__in=public_stores().order_by(),
    )


class Wishlist(generics.ListAPIView):
    queryset = DirectoryListing.objects.none()
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SavedListingSerializer

    def get_queryset(self):
        return visible_listings().filter(saved_by__user=self.request.user).select_related(
            "store__vendor", "store__category__parent",
        ).order_by("-saved_by__created_at", "pk")


class WishlistItem(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SavedListingSerializer

    @extend_schema(request=None, responses={204: None})
    def put(self, request, pk):
        listing = get_object_or_404(visible_listings(), pk=pk)
        SavedDirectoryListing.objects.get_or_create(user=request.user, listing=listing)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        SavedDirectoryListing.objects.filter(user=request.user, listing_id=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
