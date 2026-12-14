from uuid import UUID, uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.base import ContentFile
from django.http import FileResponse, Http404
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from django.utils.functional import cached_property
from drf_spectacular.utils import extend_schema
from rest_framework import generics, parsers, permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.analytics.models import AnalyticsEvent
from apps.analytics.services.analytics_service import record_directory_event
from apps.catalog.models import Category
from apps.messaging.models import Conversation, ConversationParticipant, Message, MessageAttachment
from apps.messaging.services.messaging_service import create_customer_vendor_conversation, send_message
from apps.saved_items.models import SavedStore
from apps.stores.api.serializers import PublicStoreSerializer
from apps.stores.api.views import public_stores
from apps.common.files.compensation import delete_uploaded_file_safely
from apps.common.files.storage import private_storage
from apps.common.files.validators import validate_public_image
from apps.stores.models import DirectoryListing, Store
from apps.stores.photo_storage import encode_photo
from apps.stores.services.store_service import create_store
from apps.subscriptions.constants import FeatureKeys, LimitKeys
from apps.subscriptions.exceptions import PlanLimitNotConfigured
from apps.subscriptions.services.entitlement_service import get_limit_value, has_feature
from apps.vendor_onboarding.models import VendorOnboardingApplication
from apps.vendor_onboarding.services.onboarding_service import start_onboarding
from apps.vendors.models import Vendor, VendorMembership
from apps.vendors.services.vendor_service import create_vendor


from .email_updates import notify_application, notify_directory_message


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
        _, created = SavedStore.objects.get_or_create(user=request.user, store=store)
        if created:
            record_directory_event(event_type=AnalyticsEvent.EventType.DIRECTORY_FAVORITE, store=store)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses={204: None})
    def delete(self, request, slug):
        SavedStore.objects.filter(user=request.user, store__slug=slug).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConversationSerializer(serializers.ModelSerializer):
    business = serializers.CharField(source="store.name", read_only=True)
    store_slug = serializers.SlugField(source="store.slug", read_only=True)
    participant_name = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "business", "store_slug", "status", "updated_at", "participant_name"]

    def get_participant_name(self, conversation) -> str:
        if conversation.created_by_id == self.context["request"].user.pk:
            return ""
        return conversation.created_by.first_name.strip() or "Customer"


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
    ).select_related("store", "created_by").order_by("-updated_at", "-pk")


class ConversationList(generics.ListAPIView):
    throttle_scope = "directory_chat"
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


class MessageAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageAttachment
        fields = ["id", "original_filename", "file_size_bytes"]


class MessageSerializer(serializers.ModelSerializer):
    is_mine = serializers.SerializerMethodField()
    attachments = MessageAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = Message
        fields = ["id", "body", "is_mine", "created_at", "attachments"]
        read_only_fields = fields

    def get_is_mine(self, message) -> bool:
        return message.sender_id == self.context["request"].user.pk


class SendMessageSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    attachment = serializers.FileField(required=False)

    def validate(self, attrs):
        file = attrs.get("attachment")
        if file:
            try:
                validate_public_image(file)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"attachment": exc.messages}) from exc
        elif not attrs["body"]:
            raise serializers.ValidationError({"body": "Write a message or attach an image."})
        return attrs


class MessageList(generics.ListAPIView):
    queryset = Message.objects.none()
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser]
    serializer_class = MessageSerializer
    throttle_scope = "directory_chat"

    def initial(self, request, *args, **kwargs):
        if request.method == "POST":
            self.throttle_scope = "directory_chat_send"
        super().initial(request, *args, **kwargs)

    def get_conversation(self):
        return get_object_or_404(
            directory_conversations(self.request.user), pk=self.kwargs["conversation_id"],
        )

    def get_queryset(self):
        thread = self.get_conversation()
        if thread is None:
            return self.queryset
        return thread.messages.filter(deleted_at__isnull=True).prefetch_related("attachments").order_by("-created_at", "-pk")

    def get(self, request, *args, **kwargs):
        attachment_id = request.query_params.get("attachment")
        if attachment_id is None:
            response = super().get(request, *args, **kwargs)
            response["Cache-Control"] = "private, no-store"
            return response
        try:
            attachment_id = UUID(attachment_id)
        except ValueError as exc:
            raise ValidationError({"attachment": "Choose a valid attachment."}) from exc
        attachment = get_object_or_404(
            MessageAttachment.objects.filter(message__in=self.get_queryset(), mime_type="image/webp",
                                             file__startswith="messages/directory/"),
            pk=attachment_id,
        )
        try:
            stream = private_storage().open(attachment.file.name, "rb")
        except FileNotFoundError as exc:
            raise Http404 from exc
        response = FileResponse(stream, as_attachment=True, filename=attachment.original_filename,
                                content_type="image/webp")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @extend_schema(
        request={"application/json": SendMessageSerializer, "multipart/form-data": SendMessageSerializer},
        responses={201: MessageSerializer},
    )
    def post(self, request, conversation_id):
        length = request.META.get("CONTENT_LENGTH")
        if length and (len(length) > 8 or not length.isdecimal() or int(length) > 11 * 1024 * 1024):
            return Response({"detail": "Message uploads must be 10 MB or smaller."}, status=413)
        name = None
        storage = None
        try:
            with transaction.atomic():
                conversation = self.get_conversation()
                if set(request.FILES) - {"attachment"} or len(request.FILES.getlist("attachment")) > 1:
                    raise ValidationError({"attachment": "Attach one image per message."})
                data = SendMessageSerializer(data=request.data)
                data.is_valid(raise_exception=True)
                upload = data.validated_data.get("attachment")
                conversation = Conversation.objects.select_for_update().get(pk=conversation.pk)
                message = send_message(conversation=conversation, sender=request.user, body=data.validated_data["body"])
                if upload:
                    content = encode_photo(upload)
                    storage = private_storage()
                    name = storage.save(f"messages/directory/{uuid4().hex}.webp", ContentFile(content))
                    MessageAttachment.objects.create(
                        message=message, file=name, original_filename="Chat image.webp",
                        mime_type="image/webp", file_size_bytes=len(content),
                    )
                notify_directory_message(conversation, request.user)
        except PermissionError as exc:
            raise PermissionDenied(str(exc)) from exc
        except (DjangoValidationError, ValueError) as exc:
            raise ValidationError(exc.messages if isinstance(exc, DjangoValidationError) else str(exc)) from exc
        except Exception:
            if name:
                delete_uploaded_file_safely(storage=storage, name=name)
            raise
        return Response(self.get_serializer(message).data, status=status.HTTP_201_CREATED)


def missing_directory_details(store):
    checks = {
        "store type": store.directory_type,
        "category": store.category_id,
        "town or city": store.city.strip(),
        "province": store.province.strip(),
        "description": store.description.strip(),
        "public email or phone": store.support_phone.strip() or store.support_email.strip(),
    }
    return [label for label, value in checks.items() if not value]


class OwnedBusinessSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(
        slug_field="slug", queryset=Category.objects.filter(is_active=True),
    )
    legal_name = serializers.CharField(source="vendor.legal_name", max_length=255, required=False)
    business_type = serializers.ChoiceField(source="vendor.business_type", choices=Vendor.BusinessType.choices, required=False)
    registration_number = serializers.CharField(
        source="vendor.registration_number", max_length=100,
        required=False, allow_blank=True, allow_null=True,
    )
    verification_application = serializers.SerializerMethodField()
    inventory_enabled = serializers.SerializerMethodField()
    missing_for_review = serializers.SerializerMethodField()
    logo = serializers.ImageField(read_only=True)
    banner = serializers.ImageField(read_only=True)

    class Meta:
        model = Store
        fields = [
            "id", "name", "slug", "category", "short_description", "description",
            "street_address", "city", "province", "website_url", "support_email", "support_phone", "whatsapp_number",
            "directory_type", "directory_submitted_at", "directory_review_state", "directory_review_note", "missing_for_review",
            "legal_name", "business_type", "registration_number", "logo", "banner", "status", "inventory_enabled", "verification_application",
        ]
        read_only_fields = ["id", "slug", "status", "directory_submitted_at", "directory_review_state", "directory_review_note"]

    def get_verification_application(self, store) -> str | None:
        application_id = store.vendor.onboarding_applications.filter(is_current=True).values_list("pk", flat=True).first()
        return str(application_id) if application_id else None

    def get_inventory_enabled(self, store) -> bool:
        return has_feature(vendor=store.vendor, feature_key=FeatureKeys.DIRECTORY_STOCK)

    def get_missing_for_review(self, store) -> list[str]:
        return missing_directory_details(store)

    def validate_name(self, name):
        if not slugify(name):
            raise serializers.ValidationError("Enter a name containing letters or numbers.")
        return name

    def validate_description(self, description):
        if len(description) > 2000:
            raise serializers.ValidationError("Use 2,000 characters or fewer.")
        return description

    def to_internal_value(self, data):
        number = data.get("whatsapp_number") if hasattr(data, "get") else None
        if isinstance(number, str):
            data = data.copy()
            number = number.translate(str.maketrans("", "", " -()."))
            if number.isascii() and number.isdigit() and len(number) == 10 and number.startswith("0"):
                number = "+27" + number[1:]
            data["whatsapp_number"] = number
        return super().to_internal_value(data)

    def validate_website_url(self, url):
        if url and not url.lower().startswith(("https://", "http://")):
            raise serializers.ValidationError("Enter a website starting with https:// or http://.")
        return url

    def validate(self, attrs):
        legal = attrs.get("vendor", {})
        if "registration_number" in legal:
            legal["registration_number"] = legal["registration_number"] or None
        if self.instance and self.instance.vendor.verification_status == Vendor.VerificationStatus.VERIFIED:
            if any(value != getattr(self.instance.vendor, field) for field, value in legal.items()):
                raise serializers.ValidationError({"legal_name": "Contact support to update the legal details of a verified business."})
        return attrs

    @transaction.atomic
    def update(self, instance, validated_data):
        instance = Store.objects.select_for_update().get(pk=instance.pk)
        if instance.directory_review_state == Store.DirectoryReviewState.SUBMITTED:
            raise serializers.ValidationError("This profile is under review. Wait for a decision before editing.")
        legal = validated_data.pop("vendor", {})
        if legal:
            vendor = Vendor.objects.select_for_update().get(pk=instance.vendor_id)
            changes = {field: value for field, value in legal.items() if getattr(vendor, field) != value}
            if changes and vendor.verification_status == Vendor.VerificationStatus.VERIFIED:
                raise serializers.ValidationError({"legal_name": "Contact support to update the legal details of a verified business."})
            self.save_legal_details(vendor, changes)
        store = super().update(instance, validated_data)
        if {"description", "website_url", "category"} & validated_data.keys():
            VendorOnboardingApplication.objects.filter(
                vendor_id=store.vendor_id,
                is_current=True,
                status__in=[
                    VendorOnboardingApplication.Status.DRAFT,
                    VendorOnboardingApplication.Status.ACTION_REQUIRED,
                ],
            ).update(
                business_description=store.description,
                website_url=store.website_url,
                industry=store.category.name if store.category else "",
            )
        return store

    def save_legal_details(self, vendor, changes):
        if not changes:
            return
        try:
            with transaction.atomic():
                for field, value in changes.items():
                    setattr(vendor, field, value)
                vendor.save(update_fields=[*changes, "updated_at"])
        except IntegrityError as exc:
            if changes.get("registration_number") and Vendor.objects.exclude(pk=vendor.pk).filter(
                registration_number=changes["registration_number"],
            ).exists():
                raise serializers.ValidationError({"registration_number": "This registration number is already in use."}) from exc
            raise

    def create(self, data):
        legal = data.pop("vendor", {})
        owner = self.context["request"].user
        name = data["name"]
        try:
            with transaction.atomic():
                get_user_model().objects.select_for_update(no_key=True).only("pk").get(pk=owner.pk)
                if owned_businesses(owner).filter(name__iexact=name).exists():
                    raise serializers.ValidationError({"name": "You already have a listing with this name."})
                vendor = create_vendor(
                    owner=owner, legal_name=legal.pop("legal_name", name), trading_name=name,
                    support_email=data.get("support_email", ""), support_phone=data.get("support_phone", ""),
                    **legal,
                )
                store = create_store(
                    vendor=vendor, created_by=owner, name=name,
                    description=data.get("description", ""),
                    support_email=data.get("support_email", ""),
                    support_phone=data.get("support_phone", ""),
                )
                for field in ("category", "short_description", "street_address", "city", "province", "website_url", "directory_type", "whatsapp_number"):
                    if field in data:
                        setattr(store, field, data[field])
                store.save(update_fields=["category", "short_description", "street_address", "city", "province", "website_url", "directory_type", "whatsapp_number"])
                application = start_onboarding(vendor=vendor, user=owner)
                application.business_description = store.description
                application.website_url = store.website_url
                application.industry = store.category.name
                application.save(update_fields=["business_description", "website_url", "industry", "updated_at"])
                return store
        except IntegrityError as exc:
            registration_number = legal.get("registration_number")
            if registration_number and Vendor.objects.filter(registration_number=registration_number).exists():
                raise serializers.ValidationError({"registration_number": "This registration number is already in use."}) from exc
            if Store.objects.filter(slug=slugify(name)).exists():
                raise serializers.ValidationError({"name": "Try saving again. A matching listing was just created."}) from exc
            raise


def owned_businesses(user):
    memberships = VendorMembership.objects.filter(
        user=user, role=VendorMembership.Role.OWNER, status=VendorMembership.Status.ACTIVE,
    )
    return Store.objects.filter(vendor_id__in=memberships.values("vendor_id")).select_related("category", "vendor").order_by("name", "pk")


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


class DirectorySubmissionConfirmation(serializers.Serializer):
    authorized_representative = serializers.BooleanField()

    def validate_authorized_representative(self, value):
        if not value:
            raise serializers.ValidationError("Confirm that you own this business or have permission to register it.")
        return value


class DirectorySubmission(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]
    queryset = Store.objects.none()
    serializer_class = OwnedBusinessSerializer
    throttle_scope = "directory_listing"

    @extend_schema(request=DirectorySubmissionConfirmation, responses={200: OwnedBusinessSerializer})
    @transaction.atomic
    def post(self, request, pk):
        store = get_object_or_404(owned_businesses(request.user).select_for_update(of=("self",)), pk=pk)
        if store.status != Store.Status.DRAFT:
            raise ValidationError("Only draft businesses can be submitted.")
        missing = missing_directory_details(store)
        if missing:
            raise ValidationError({"profile": "Complete these fields before submitting: " + ", ".join(missing) + "."})
        if store.directory_review_state in (Store.DirectoryReviewState.APPROVED, Store.DirectoryReviewState.REJECTED):
            raise ValidationError("This application is closed. Contact Mzansi support for help.")
        if store.directory_review_state != Store.DirectoryReviewState.SUBMITTED:
            confirmation = DirectorySubmissionConfirmation(data=request.data)
            confirmation.is_valid(raise_exception=True)
            store.directory_submitted_at = timezone.now()
            store.directory_authorized_at = store.directory_submitted_at
            store.directory_review_state = Store.DirectoryReviewState.SUBMITTED
            store.save(update_fields=["directory_submitted_at", "directory_authorized_at", "directory_review_state", "updated_at"])
            notify_application(
                request.user, store, "directory.application_submitted",
                "We received your business application. You can check its status in the business dashboard.",
            )
        return Response(self.get_serializer(store).data)


class PublicListingSerializer(serializers.ModelSerializer):
    class Meta:
        model = DirectoryListing
        fields = ["id", "name", "description", "listing_type", "price_type", "price", "image"]
        read_only_fields = fields


class ListingSerializer(PublicListingSerializer):
    class Meta(PublicListingSerializer.Meta):
        fields = PublicListingSerializer.Meta.fields + ["is_visible", "stock_quantity"]
        read_only_fields = ["id"]

    def validate_image(self, file):
        if file:
            try:
                validate_public_image(file)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.messages) from exc
        return file

    def validate_description(self, description):
        if len(description) > 2000:
            raise serializers.ValidationError("Use 2,000 characters or fewer.")
        return description

    def validate(self, attrs):
        listing_type = attrs.get("listing_type", getattr(self.instance, "listing_type", None))
        stock = attrs.get("stock_quantity", getattr(self.instance, "stock_quantity", None))
        if listing_type != DirectoryListing.Type.PRODUCT and stock is not None:
            if attrs.get("stock_quantity") is not None:
                raise serializers.ValidationError({"stock_quantity": "Track stock only for products."})
            attrs["stock_quantity"] = None
        if "stock_quantity" in attrs and attrs["stock_quantity"] is not None:
            vendor = self.context["view"].store.vendor
            if not has_feature(vendor=vendor, feature_key=FeatureKeys.DIRECTORY_STOCK):
                raise serializers.ValidationError({"stock_quantity": "Stock tracking requires an eligible plan."})
        kind = attrs.get("price_type", getattr(self.instance, "price_type", None))
        price = attrs.get("price", getattr(self.instance, "price", None))
        if kind == DirectoryListing.PriceType.QUOTE:
            attrs["price"] = None
        elif price is None or price < 0:
            raise serializers.ValidationError({"price": "Enter a non-negative price."})
        return attrs


class PublicListingList(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    queryset = DirectoryListing.objects.none()
    serializer_class = PublicListingSerializer

    def get_queryset(self):
        store = get_object_or_404(public_stores(), slug=self.kwargs["slug"])
        return store.directory_listings.filter(is_visible=True)


class OwnedListings:
    permission_classes = [permissions.IsAuthenticated]
    queryset = DirectoryListing.objects.none()
    serializer_class = ListingSerializer
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser]
    throttle_scope = "directory_listing"

    @cached_property
    def store(self):
        return get_object_or_404(owned_businesses(self.request.user), pk=self.kwargs["store_id"])

    def get_queryset(self):
        return self.store.directory_listings.all()

    def save_listing(self, serializer, **kwargs):
        previous = serializer.instance.image if serializer.instance else None
        try:
            with transaction.atomic():
                listing = serializer.save(**kwargs)
                if previous and previous.name != listing.image.name:
                    transaction.on_commit(lambda: previous.storage.delete(previous.name), robust=True)
        except DjangoValidationError as exc:
            raise ValidationError({"image": exc.messages}) from exc


class OwnedListingList(OwnedListings, generics.ListCreateAPIView):
    def create(self, request, *args, **kwargs):
        self.get_queryset()
        return super().create(request, *args, **kwargs)

    @transaction.atomic
    def perform_create(self, serializer):
        store = Store.objects.select_for_update().get(pk=self.store.pk)
        try:
            limit = get_limit_value(vendor=store.vendor, limit_key=LimitKeys.MAX_DIRECTORY_LISTINGS)
        except PlanLimitNotConfigured:
            limit = 50
        if limit is not None and store.directory_listings.count() >= limit:
            raise ValidationError(f"Your plan allows up to {limit} products and services per business.")
        self.save_listing(serializer, store=store)


class OwnedListingDetail(OwnedListings, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def perform_update(self, serializer):
        self.save_listing(serializer)

    @transaction.atomic
    def perform_destroy(self, instance):
        image = instance.image
        instance.delete()
        if image:
            transaction.on_commit(lambda: image.storage.delete(image.name), robust=True)


class ContactEventSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(choices=["phone", "email", "website", "whatsapp"])


class ContactEvent(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]
    queryset = Store.objects.none()
    serializer_class = ContactEventSerializer
    throttle_scope = "directory_event"

    @extend_schema(responses={204: None})
    def post(self, request, slug):
        store = get_object_or_404(public_stores(), slug=slug)
        data = self.get_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        record_directory_event(event_type=AnalyticsEvent.EventType.DIRECTORY_CONTACT, store=store,
                               metadata={"channel": data.validated_data["channel"]})
        return Response(status=status.HTTP_204_NO_CONTENT)
