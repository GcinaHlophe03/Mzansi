from django.urls import path

from .views import (
    ConversationList, FavoriteDetail, FavoriteList, MessageList,
    OwnedBusinessDetail, OwnedBusinessList, DirectorySubmission,
    OwnedListingDetail, OwnedListingList, PublicListingList,
)

urlpatterns = [
    path("stores/<slug:slug>/listings/", PublicListingList.as_view(), name="directory-store-listings"),
    path("my-businesses/<uuid:pk>/submit/", DirectorySubmission.as_view(), name="directory-submit"),
    path("my-businesses/<uuid:store_id>/listings/", OwnedListingList.as_view(), name="directory-listings"),
    path("my-businesses/<uuid:store_id>/listings/<uuid:pk>/", OwnedListingDetail.as_view(), name="directory-listing"),

    path("my-businesses/", OwnedBusinessList.as_view(), name="directory-my-businesses"),
    path("my-businesses/<uuid:pk>/", OwnedBusinessDetail.as_view(), name="directory-my-business"),
    path("favorites/", FavoriteList.as_view(), name="directory-favorites"),
    path("favorites/<slug:slug>/", FavoriteDetail.as_view(), name="directory-favorite"),
    path("conversations/", ConversationList.as_view(), name="directory-conversations"),
    path("conversations/<uuid:conversation_id>/messages/", MessageList.as_view(), name="directory-messages"),
]
