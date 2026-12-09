from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.catalog.models import Category
from apps.messaging.models import Conversation, ConversationParticipant, Message
from apps.messaging.services.messaging_service import create_customer_vendor_conversation, send_message
from apps.saved_items.models import SavedStore
from apps.stores.api.serializers import PublicStoreSerializer
from apps.stores.api.views import public_stores
from apps.stores.models import Store
from apps.stores.services.store_service import create_store
from apps.vendors.models import VendorMembership
from apps.vendors.services.vendor_service import create_vendor


class FavoriteList(generics.ListAPIView):
    queryset = public_stores().none()
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PublicStoreSerializer

    def get_queryset(self):
        return public_stores().filter(saved_by__user=self.request.user)


class FavoriteDetail(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    queryset = SavedStore.objects.none()
    serializer_class = PublicStoreSerializer

    @extend_schema(request=None, responses={204: None})
    def put(self, request, slug):
        store = get_object_or_404(public_stores(), slug=slug)
        SavedStore.objects.get_or_create(user=request.user, store=store)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses={204: None})
    def delete(self, request, slug):
        SavedStore.objects.filter(user=request.user, store__slug=slug).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConversationSerializer(serializers.ModelSerializer):
    business = serializers.CharField(source="store.name", read_only=True)
    store_slug = serializers.SlugField(source="store.slug", read_only=True)

    class Meta:
        model = Conversation
        fields = ["id", "business", "store_slug", "status", "updated_at"]


class StartConversationSerializer(serializers.Serializer):
    store_slug = serializers.SlugField()


def directory_conversations(user):
    active_vendor_membership = VendorMembership.objects.filter(
        vendor_id=OuterRef("vendor_id"), user=user, status=VendorMembership.Status.ACTIVE,
    )
    access = (
        Q(participants__role=ConversationParticipant.Role.CUSTOMER, created_by=user)
        | (Q(participants__role=ConversationParticipant.Role.VENDOR_STAFF) & Exists(active_vendor_membership))
    )
    return Conversation.objects.filter(
        access,
        conversation_type=Conversation.ConversationType.CUSTOMER_VENDOR,
        store__isnull=False,
        participants__user=user,
        participants__is_active=True,
    ).select_related("store").order_by("-updated_at", "-pk")


class ConversationList(generics.ListAPIView):
    queryset = Conversation.objects.none()
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return directory_conversations(self.request.user)

    @extend_schema(request=StartConversationSerializer, responses={200: ConversationSerializer, 201: ConversationSerializer})
    @transaction.atomic
    def post(self, request):
        data = StartConversationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        store = get_object_or_404(public_stores(), slug=data.validated_data["store_slug"])
        get_user_model().objects.select_for_update(no_key=True).only("pk").get(pk=request.user.pk)
        existing = self.get_queryset().filter(
            store=store, created_by=request.user, status=Conversation.Status.OPEN,
        ).first()
        if existing:
            return Response(self.get_serializer(existing).data)
        owner = VendorMembership.objects.filter(
            vendor=store.vendor, role=VendorMembership.Role.OWNER,
            status=VendorMembership.Status.ACTIVE, user__is_active=True,
        ).exclude(user=request.user).select_related("user").order_by("pk").first()
        if owner is None:
            raise ValidationError({"store_slug": "This business cannot receive messages right now."})
        conversation = create_customer_vendor_conversation(
            customer=request.user, vendor=store.vendor, store=store, vendor_user=owner.user,
        )
        return Response(self.get_serializer(conversation).data, status=status.HTTP_201_CREATED)


class MessageSerializer(serializers.ModelSerializer):
    is_mine = serializers.SerializerMethodField()
    body = serializers.CharField(max_length=2000, trim_whitespace=True)

    class Meta:
        model = Message
        fields = ["id", "body", "is_mine", "created_at"]
        read_only_fields = ["id", "created_at"]

    def get_is_mine(self, message) -> bool:
        return message.sender_id == self.context["request"].user.pk


class MessageList(generics.ListAPIView):
    queryset = Message.objects.none()
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MessageSerializer

    def get_conversation(self):
        return get_object_or_404(
            directory_conversations(self.request.user), pk=self.kwargs["conversation_id"],
        )

    def get_queryset(self):
        return self.get_conversation().messages.filter(deleted_at__isnull=True).order_by("-created_at", "-pk")

    @extend_schema(request=MessageSerializer, responses={201: MessageSerializer})
    @transaction.atomic
    def post(self, request, conversation_id):
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        conversation = self.get_conversation()
        conversation = Conversation.objects.select_for_update().get(pk=conversation.pk)
        try:
            message = send_message(conversation=conversation, sender=request.user, body=data.validated_data["body"])
        except PermissionError as exc:
            raise PermissionDenied(str(exc)) from exc
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        return Response(self.get_serializer(message).data, status=status.HTTP_201_CREATED)


class OwnedBusinessSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(
        slug_field="slug", queryset=Category.objects.filter(is_active=True),
    )
    logo = serializers.ImageField(read_only=True)
    banner = serializers.ImageField(read_only=True)

    class Meta:
        model = Store
        fields = ["id", "name", "slug", "category", "description", "support_email",
                  "support_phone", "logo", "banner", "status"]
        read_only_fields = ["id", "slug", "status"]

    def validate_name(self, name):
        if not slugify(name):
            raise serializers.ValidationError("Enter a name containing letters or numbers.")
        return name

    def validate_description(self, description):
        if len(description) > 2000:
            raise serializers.ValidationError("Use 2,000 characters or fewer.")
        return description

    def create(self, data):
        owner = self.context["request"].user
        name = data["name"]
        try:
            with transaction.atomic():
                get_user_model().objects.select_for_update(no_key=True).only("pk").get(pk=owner.pk)
                if owned_businesses(owner).filter(name__iexact=name).exists():
                    raise serializers.ValidationError({"name": "You already have a listing with this name."})
                vendor = create_vendor(owner=owner, legal_name=name, trading_name=name)
                store = create_store(
                    vendor=vendor, created_by=owner, name=name,
                    description=data.get("description", ""),
                    support_email=data.get("support_email", ""),
                    support_phone=data.get("support_phone", ""),
                )
                store.category = data["category"]
                store.save(update_fields=["category"])
                return store
        except IntegrityError as exc:
            if Store.objects.filter(slug=slugify(name)).exists():
                raise serializers.ValidationError({"name": "Try saving again. A matching listing was just created."}) from exc
            raise


def owned_businesses(user):
    memberships = VendorMembership.objects.filter(
        user=user, role=VendorMembership.Role.OWNER, status=VendorMembership.Status.ACTIVE,
    )
    return Store.objects.filter(vendor_id__in=memberships.values("vendor_id")).select_related("category").order_by("name", "pk")


class OwnedBusinessList(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    queryset = Store.objects.none()
    serializer_class = OwnedBusinessSerializer
    throttle_scope = "directory_listing"

    def get_queryset(self):
        return owned_businesses(self.request.user)


class OwnedBusinessDetail(generics.RetrieveUpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    queryset = Store.objects.none()
    serializer_class = OwnedBusinessSerializer
    throttle_scope = "directory_listing"
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return owned_businesses(self.request.user)
