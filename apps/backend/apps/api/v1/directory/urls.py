from django.urls import path

from .views import ConversationList, FavoriteDetail, FavoriteList, MessageList

urlpatterns = [
    path("favorites/", FavoriteList.as_view(), name="directory-favorites"),
    path("favorites/<slug:slug>/", FavoriteDetail.as_view(), name="directory-favorite"),
    path("conversations/", ConversationList.as_view(), name="directory-conversations"),
    path("conversations/<uuid:conversation_id>/messages/", MessageList.as_view(), name="directory-messages"),
]
