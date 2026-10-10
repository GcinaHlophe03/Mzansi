from django.db.models import Q

from apps.messaging.models import (
    Conversation,
)


def get_user_conversations(
    user,
):
    return (
        Conversation.objects
        .filter(
            participants__user=user,
            participants__is_active=True,
        )
        .distinct()
        .prefetch_related(
            "participants__user",
        )
    )