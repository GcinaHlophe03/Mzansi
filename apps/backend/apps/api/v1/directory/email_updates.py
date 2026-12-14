from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.messaging.models import Conversation, ConversationParticipant
from apps.notifications.models import Notification
from apps.notifications.services.notification_service import create_notification
from apps.stores.api.serializers import PublicStoreSerializer
from apps.stores.models import DirectoryReview
from apps.vendors.models import VendorMembership


def notify_directory_message(conversation, sender):
    participants = conversation.participants.filter(
        is_active=True, user__is_active=True, user__email_verified=True,
    ).exclude(user=sender).select_related("user")
    if conversation.conversation_type == Conversation.ConversationType.SUPPORT:
        participants = participants.filter(user_id=conversation.created_by_id)
        title = "Mzansi support replied"
        path = "/dashboard/business/"
        event_key = "directory.support_reply"
    else:
        title = "New message on Mzansi"
        path = f"/#messages/{conversation.pk}"
        event_key = "directory.new_message"
    conversation_id = str(conversation.pk)
    recent_recipients = Notification.objects.filter(
        event_key=event_key, data__conversation_id=conversation_id,
        created_at__gte=timezone.now() - timedelta(minutes=10),
    ).values_list("user_id", flat=True)
    for participant in participants.exclude(user_id__in=recent_recipients):
        if participant.role == ConversationParticipant.Role.VENDOR_STAFF and not VendorMembership.objects.filter(
            vendor_id=conversation.vendor_id, user_id=participant.user_id, status=VendorMembership.Status.ACTIVE,
        ).exists():
            continue
        create_notification(
            user=participant.user, event_key=event_key, title=title,
            body=f"You have a new message. Sign in to read it and reply.\n\n{settings.WEB_URL.rstrip('/')}{path}",
            data={"conversation_id": conversation_id},
        )


def notify_application(user, store, event_key, message, **data):
    if not user.is_active or not user.email_verified:
        return
    home = settings.WEB_URL.rstrip("/")
    subject = "Mzansi application update"
    body = f"{store.name}: {message}\n\nOpen your dashboard: {home}/dashboard/business/"
    if data.get("decision") == DirectoryReview.Decision.APPROVED:
        listing = PublicStoreSerializer().get_directory_path(store)
        subject = f"Your Mzansi listing is live: {store.name}"
        body = (
            f"Good news! {store.name} has been approved and published on Mzansi.\n\n"
            "Check your public profile from a customer’s point of view. Make sure your photos, opening hours and contact details are up to date.\n\n"
            "Share your listing with customers so they can browse your catalogue and message you directly. Check your inbox for enquiries and keep your listings current.\n\n"
            f"Manage your listing: {home}/dashboard/business/\n\n"
            f"View your listing: {home}{listing}"
        )
        data.update(
            email_banner="Your listing is approved",
            email_action_label="View your public listing",
            email_action_path=listing,
        )
    create_notification(
        user=user, event_key=event_key, title=subject, body=body,
        data={"store_id": str(store.pk), **data},
    )


def notify_application_decision(store, decision):
    message = {
        DirectoryReview.Decision.APPROVED: "Your business was approved and published.",
        DirectoryReview.Decision.CHANGES: "Mzansi requested changes to your application.",
        DirectoryReview.Decision.REJECTED: "Your business application was declined.",
    }[decision]
    owners = VendorMembership.objects.filter(
        vendor_id=store.vendor_id, role=VendorMembership.Role.OWNER, status=VendorMembership.Status.ACTIVE,
    ).select_related("user")
    for membership in owners:
        notify_application(membership.user, store, "directory.application_reviewed", message, decision=decision)
