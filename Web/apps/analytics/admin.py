from django.contrib import admin
from .models import FeatureSnapshot, MLModel, ObservedOutcome, Prediction, PredictionRun, RiskEvaluation


@admin.register(RiskEvaluation)
class RiskEvaluationAdmin(admin.ModelAdmin):
    list_display = ("socio", "level", "probability", "evaluated_at", "model_version")
    list_filter = ("level", "evaluated_at")
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name")
    readonly_fields = ("evaluated_at",)


@admin.register(MLModel)
class MLModelAdmin(admin.ModelAdmin):
    list_display = ("objective", "algorithm", "version", "dataset_version", "trained_at", "is_active")
    list_filter = ("objective", "algorithm", "is_active")
    search_fields = ("algorithm", "version", "dataset_version")


@admin.register(FeatureSnapshot)
class FeatureSnapshotAdmin(admin.ModelAdmin):
    list_display = ("socio", "cutoff_date", "available_history_days", "feature_version")
    list_filter = ("cutoff_date", "feature_version")
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name")


@admin.register(PredictionRun)
class PredictionRunAdmin(admin.ModelAdmin):
    list_display = ("objective", "model", "status", "requested_by", "created_at", "completed_count")
    list_filter = ("objective", "status", "created_at")
    readonly_fields = ("created_at", "started_at", "finished_at")


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ("socio", "run", "predicted_value", "score", "risk_level", "created_at")
    list_filter = ("run__objective", "risk_level", "created_at")
    search_fields = ("socio__dni", "socio__first_name", "socio__last_name")
    readonly_fields = ("created_at",)


@admin.register(ObservedOutcome)
class ObservedOutcomeAdmin(admin.ModelAdmin):
    list_display = ("prediction", "observed_value", "period_start", "period_end", "observed_at")
    list_filter = ("period_start", "period_end")
    readonly_fields = ("observed_at",)
