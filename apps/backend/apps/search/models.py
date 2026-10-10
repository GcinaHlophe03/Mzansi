import uuid

from django.conf import settings
from django.db import models


class SearchQueryLog(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="search_queries",
    )

    query = models.CharField(
        max_length=500,
        blank=True,
    )

    filters = models.JSONField(
        default=dict,
        blank=True,
    )

    result_count = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        db_table = "search_query_log"
        ordering = ["-created_at"]