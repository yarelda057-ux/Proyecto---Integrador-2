from django.contrib import admin
from .models import RiskEvaluation


@admin.register(RiskEvaluation)
class RiskEvaluationAdmin(admin.ModelAdmin):
    list_display = ("socio", "level", "probability", "evaluated_at", "model_version")
    list_filter = ("level", "evaluated_at")
    search_fields = ("socio__code", "socio__first_name", "socio__last_name")
    readonly_fields = ("evaluated_at",)
