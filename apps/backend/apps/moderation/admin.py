from django.contrib import admin

from .models import (
    Dispute,
    DisputeEvidence,
    ModerationAction,
    ModerationCase,
    Report,
)

admin.site.register(Report)
admin.site.register(ModerationCase)
admin.site.register(ModerationAction)
admin.site.register(Dispute)
admin.site.register(DisputeEvidence)