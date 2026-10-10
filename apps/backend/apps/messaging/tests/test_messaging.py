from django.test import TestCase

from apps.accounts.models import User
from apps.messaging.models import (
    Conversation,
    ConversationParticipant,
)
from apps.messaging.services.messaging_service import (
    send_message,
)


class MessagingTests(TestCase):

    def test_non_participant_cannot_send_message(
        self,
    ):
        creator = User.objects.create_user(
            email="creator@mzansi.co.za",
            password="Password123!",
        )

        outsider = User.objects.create_user(
            email="outsider@mzansi.co.za",
            password="Password123!",
        )

        conversation = (
            Conversation.objects.create(
                conversation_type=(
                    Conversation
                    .ConversationType
                    .SUPPORT
                ),
                created_by=creator,
            )
        )

        (
            ConversationParticipant.objects
            .create(
                conversation=conversation,
                user=creator,
                role=(
                    ConversationParticipant
                    .Role
                    .CUSTOMER
                ),
            )
        )

        with self.assertRaises(
            PermissionError
        ):
            send_message(
                conversation=conversation,
                sender=outsider,
                body="I should not be here.",
            )