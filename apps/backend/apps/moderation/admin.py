from django.contrib import admin

from .models import (
    Dispute,
    DisputeEvidence,
    ModerationAction,
    ModerationCase,
    Report,
    ReportEvidence,
)

admin.site.register(Report)
admin.site.register(ReportEvidence)
admin.site.register(ModerationCase)
admin.site.register(ModerationAction)
admin.site.register(Dispute)
admin.site.register(DisputeEvidence)