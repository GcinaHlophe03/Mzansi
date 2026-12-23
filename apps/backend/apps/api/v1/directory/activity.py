from datetime import timedelta

from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.analytics.models import AnalyticsEvent
from apps.messaging.models import Conversation, Message
from apps.stores.models import Store

from .dashboard import StaffDirectoryPermission
from .views import owned_businesses


class ActivityRangeSerializer(serializers.Serializer):
    days = serializers.ChoiceField(choices=[7, 30, 90], default=30)


class ActivityResponseSerializer(serializers.Serializer):
    totals = serializers.DictField(child=serializers.IntegerField())
    daily = serializers.ListField(child=serializers.DictField())


def grouped(queryset, field, key, since, by_date):
    for row in queryset.filter(**{f"{field}__date__gte": since}).annotate(
        day=TruncDate(field),
    ).values("day").annotate(total=Count("pk")).order_by():
        if row["day"] in by_date:
            by_date[row["day"]][key] = row["total"]


class DirectoryActivity(APIView):
    permission_classes = [permissions.IsAuthenticated]
    platform = False

    @extend_schema(parameters=[OpenApiParameter("days", int, enum=[7, 30, 90])],
                   responses=ActivityResponseSerializer)
    def get(self, request):
        period = ActivityRangeSerializer(data=request.query_params)
        period.is_valid(raise_exception=True)
        days = period.validated_data["days"]
        today = timezone.localdate()
        since = today - timedelta(days=days - 1)
        metric_events = {
            "views": AnalyticsEvent.EventType.STORE_VIEW,
            "contact_clicks": AnalyticsEvent.EventType.DIRECTORY_CONTACT,
            "favorites_added": AnalyticsEvent.EventType.DIRECTORY_FAVORITE,
        }
        keys = [*metric_events, "conversations", "messages"]
        if self.platform:
            keys += ["new_accounts", "store_submissions"]
        by_date = {since + timedelta(days=i): dict.fromkeys(keys, 0) for i in range(days)}
        scope = Store.objects.all() if self.platform else owned_businesses(request.user)
        events = AnalyticsEvent.objects.filter(store__in=scope, event_type__in=metric_events.values(),
                                               occurred_at__date__gte=since)
        event_keys = {event_type: name for name, event_type in metric_events.items()}
        for row in events.annotate(day=TruncDate("occurred_at")).values("day", "event_type").annotate(total=Count("pk")).order_by():
            if row["day"] in by_date:
                by_date[row["day"]][event_keys[row["event_type"]]] = row["total"]
        conversations = Conversation.objects.filter(
            store__in=scope, conversation_type=Conversation.ConversationType.CUSTOMER_VENDOR,
        )
        grouped(conversations, "created_at", "conversations", since, by_date)
        grouped(Message.objects.filter(conversation__in=conversations, deleted_at__isnull=True),
                "created_at", "messages", since, by_date)
        if self.platform:
            grouped(User.objects.filter(is_staff=False), "date_joined", "new_accounts", since, by_date)
            grouped(scope, "directory_submitted_at", "store_submissions", since, by_date)
        return Response({
            "totals": {key: sum(row[key] for row in by_date.values()) for key in keys},
            "daily": [{"date": day.isoformat(), **row} for day, row in by_date.items()],
        })


class StaffActivity(DirectoryActivity):
    permission_classes = [StaffDirectoryPermission]
    platform = True
