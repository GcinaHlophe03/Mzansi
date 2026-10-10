from django.db import transaction
from django.utils import timezone

from apps.messaging.models import (
    Conversation,
    ConversationParticipant,
    Message,
)


@transaction.atomic
def create_customer_vendor_conversation(
    *,
    customer,
    vendor,
    store,
    vendor_user,
    subject="",
):
    conversation = (
        Conversation.objects.create(
            conversation_type=(
                Conversation
                .ConversationType
                .CUSTOMER_VENDOR
            ),
            subject=subject,
            vendor=vendor,
            store=store,
            created_by=customer,
        )
    )

    ConversationParticipant.objects.create(
        conversation=conversation,
        user=customer,
        role=(
            ConversationParticipant
            .Role
            .CUSTOMER
        ),
    )

    ConversationParticipant.objects.create(
        conversation=conversation,
        user=vendor_user,
        role=(
            ConversationParticipant
            .Role
            .VENDOR_STAFF
        ),
    )

    return conversation


@transaction.atomic
def send_message(
    *,
    conversation,
    sender,
    body,
):
    participant = (
        ConversationParticipant.objects
        .filter(
            conversation=conversation,
            user=sender,
            is_active=True,
        )
        .first()
    )

    if not participant:
        raise PermissionError(
            "User is not a conversation participant."
        )

    if conversation.status != (
        Conversation.Status.OPEN
    ):
        raise ValueError(
            "Conversation is closed."
        )

    message = Message.objects.create(
        conversation=conversation,
        sender=sender,
        body=body,
    )

    conversation.save(
        update_fields=[
            "updated_at",
        ]
    )

    return message


def mark_conversation_read(
    *,
    conversation,
    user,
):
    participant = (
        ConversationParticipant.objects
        .get(
            conversation=conversation,
            user=user,
        )
    )

    participant.last_read_at = (
        timezone.now()
    )

    participant.save(
        update_fields=[
            "last_read_at",
        ]
    )

    return participant