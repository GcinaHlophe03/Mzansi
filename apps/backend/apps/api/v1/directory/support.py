from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, permissions, serializers

from apps.messaging.models import Conversation, ConversationParticipant
from apps.vendors.models import Vendor

from .views import MessageList, owned_businesses

SUPPORT_SUBJECT = "Directory business support"


def support_threads():
    return Conversation.objects.filter(
        conversation_type=Conversation.ConversationType.SUPPORT,
        subject=SUPPORT_SUBJECT,
        store__isnull=False,
    )


class OwnerSupportThread(MessageList):
    throttle_scope = "directory_support"

    def get_conversation(self):
        store = get_object_or_404(owned_businesses(self.request.user), pk=self.kwargs["conversation_id"])
        threads = support_threads().filter(store=store, created_by=self.request.user)
        if self.request.method != "POST":
            return threads.first()
        Vendor.objects.select_for_update().get(pk=store.vendor_id)
        thread, _ = support_threads().get_or_create(
            store=store, created_by=self.request.user,
            defaults={"vendor": store.vendor, "conversation_type": Conversation.ConversationType.SUPPORT,
                      "subject": SUPPORT_SUBJECT},
        )
        ConversationParticipant.objects.get_or_create(
            conversation=thread, user=self.request.user,
            defaults={"role": ConversationParticipant.Role.VENDOR_STAFF},
        )
        return thread

    def get_queryset(self):
        thread = self.get_conversation()
        return self.queryset if thread is None else thread.messages.filter(
            deleted_at__isnull=True,
        ).order_by("-created_at", "-pk")


class StaffSupportPermission(permissions.IsAdminUser):
    def has_permission(self, request, view):
        required = ["messaging.view_conversation", "messaging.view_message"]
        if request.method not in permissions.SAFE_METHODS:
            required.append("messaging.add_message")
        return super().has_permission(request, view) and request.user.has_perms(required)


class StaffSupportEntry(serializers.ModelSerializer):
    business = serializers.CharField(source="store.name")
    owner = serializers.EmailField(source="created_by.email")

    class Meta:
        model = Conversation
        fields = ["id", "business", "owner", "updated_at"]
        read_only_fields = fields


class StaffSupportList(generics.ListAPIView):
    permission_classes = [StaffSupportPermission]
    queryset = support_threads().select_related("store", "created_by").order_by("-updated_at", "-pk")
    serializer_class = StaffSupportEntry


@extend_schema_view(get=extend_schema(operation_id="v1_directory_staff_support_messages_list"))
class StaffSupportThread(MessageList):
    throttle_scope = "directory_support"
    permission_classes = [StaffSupportPermission]

    def get_conversation(self):
        return get_object_or_404(support_threads(), pk=self.kwargs["conversation_id"])

    @transaction.atomic
    def post(self, request, conversation_id):
        conversation = get_object_or_404(support_threads().select_for_update(), pk=conversation_id)
        ConversationParticipant.objects.get_or_create(
            conversation=conversation, user=request.user, defaults={"role": ConversationParticipant.Role.SUPPORT},
        )
        return super().post(request, conversation_id)
