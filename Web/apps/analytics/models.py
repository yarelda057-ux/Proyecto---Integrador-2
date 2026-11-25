from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import F, Q
from apps.members.models import Socio


class MLModel(models.Model):
    class Objective(models.TextChoices):
        ADHERENCE = "adherence", "Adherencia"
        PERMANENCE = "permanence", "Permanencia"
        CHURN = "churn", "Abandono"

    objective = models.CharField("objetivo", max_length=12, choices=Objective.choices)
    algorithm = models.CharField("algoritmo", max_length=50)
    version = models.CharField("versión", max_length=40)
    dataset_version = models.CharField("versión del dataset", max_length=40, blank=True)
    artifact_path = models.CharField("ruta del archivo entrenado", max_length=500)
    metrics = models.JSONField("métricas de evaluación", default=dict, blank=True)
    trained_at = models.DateTimeField("fecha de entrenamiento", null=True, blank=True)
    is_active = models.BooleanField("activo", default=True)
    created_at = models.DateTimeField("registrado", auto_now_add=True)

    class Meta:
        ordering = ("objective", "-created_at")
        constraints = [models.UniqueConstraint(fields=("objective", "version"), name="unique_objective_model_version")]
        verbose_name = "modelo de Machine Learning"
        verbose_name_plural = "modelos de Machine Learning"

    def __str__(self):
        return f"{self.get_objective_display()} · {self.algorithm} · {self.version}"


class FeatureSnapshot(models.Model):
    """Datos congelados que recibe un modelo en un corte determinado."""

    class Gender(models.TextChoices):
        FEMALE = "F", "Femenino"
        MALE = "M", "Masculino"
        OTHER = "O", "Otro"
        UNSPECIFIED = "N", "Prefiere no especificar"

    class PlanType(models.TextChoices):
        SMART = "Smart", "Smart"
        BLACK = "Black", "Black"

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="feature_snapshots")
    cutoff_date = models.DateField("fecha de corte")
    feature_version = models.CharField("versión de variables", max_length=20, default="v1")
    available_history_days = models.PositiveSmallIntegerField("días de historial disponible", default=0)
    age = models.PositiveSmallIntegerField("edad")
    gender = models.CharField("género", max_length=1, choices=Gender.choices)
    plan_type = models.CharField("tipo de plan", max_length=10, choices=PlanType.choices)
    tenure_days = models.PositiveIntegerField("antigüedad en días")
    visits_per_week = models.DecimalField("visitas por semana", max_digits=4, decimal_places=1)
    visit_variation = models.DecimalField("variación de visitas porcentual", max_digits=6, decimal_places=2, null=True, blank=True)
    days_since_last_visit = models.PositiveSmallIntegerField("días desde última visita")
    rejected_payments_3m = models.PositiveSmallIntegerField("pagos rechazados en 3 meses")
    class_reservations_month = models.PositiveSmallIntegerField("reservas de clase en el mes")
    app_uses_month = models.PositiveSmallIntegerField("usos de app en el mes")
    complaints_6m = models.PositiveSmallIntegerField("reclamos en 6 meses")
    membership_days_to_expiry = models.IntegerField("días hasta vencimiento al corte", null=True, blank=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        ordering = ("-cutoff_date",)
        constraints = [models.UniqueConstraint(fields=("socio", "cutoff_date", "feature_version"), name="unique_member_feature_cutoff")]
        indexes = [models.Index(fields=("socio", "-cutoff_date"), name="feature_member_cutoff_idx")]
        verbose_name = "foto analítica"
        verbose_name_plural = "fotos analíticas"

    def __str__(self):
        return f"{self.socio} · {self.cutoff_date} · {self.feature_version}"


class PredictionRun(models.Model):
    is_archived = models.BooleanField("ejecución archivada", default=False)
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        RUNNING = "running", "En ejecución"
        COMPLETED = "completed", "Completada"
        FAILED = "failed", "Fallida"

    class Objective(models.TextChoices):
        ADHERENCE = "adherence", "Adherencia"
        PERMANENCE = "permanence", "Permanencia"
        CHURN = "churn", "Abandono"

    objective = models.CharField("objetivo", max_length=12, choices=Objective.choices)
    model = models.ForeignKey(MLModel, on_delete=models.PROTECT, related_name="runs")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="prediction_runs",
    )
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.PENDING)
    period_start = models.DateField("inicio del período evaluado")
    period_end = models.DateField("fin del período evaluado")
    started_at = models.DateTimeField("inicio de ejecución", null=True, blank=True)
    finished_at = models.DateTimeField("fin de ejecución", null=True, blank=True)
    requested_count = models.PositiveIntegerField("socios solicitados", default=0)
    completed_count = models.PositiveIntegerField("socios procesados", default=0)
    error_message = models.TextField("detalle del error", blank=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [models.CheckConstraint(condition=Q(period_end__gte=F("period_start")), name="prediction_run_period_end_after_start")]
        indexes = [models.Index(fields=("objective", "-created_at"), name="run_objective_created_idx")]
        verbose_name = "ejecución de predicción"
        verbose_name_plural = "ejecuciones de predicción"

    def __str__(self):
        return f"{self.get_objective_display()} · {self.created_at:%Y-%m-%d %H:%M}"


class Prediction(models.Model):
    class RiskLevel(models.TextChoices):
        HIGH = "high", "Alto"
        MEDIUM = "medium", "Medio"
        LOW = "low", "Bajo"

    run = models.ForeignKey(PredictionRun, on_delete=models.PROTECT, related_name="predictions")
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="predictions")
    feature_snapshot = models.ForeignKey(FeatureSnapshot, on_delete=models.PROTECT, related_name="predictions")
    predicted_value = models.CharField("resultado predicho", max_length=30)
    score = models.DecimalField("puntaje/confianza", max_digits=5, decimal_places=4, null=True, blank=True)
    probabilities = models.JSONField("probabilidades por clase", default=dict, blank=True)
    risk_level = models.CharField("nivel de riesgo", max_length=8, choices=RiskLevel.choices, blank=True)
    created_at = models.DateTimeField("generada", auto_now_add=True)

    @property
    def predicted_probability(self):
        """Probability of the displayed class; score keeps the positive-class risk."""
        key = {
            "Abandona": "1", "No abandona": "0",
            "Cumple meta": "1", "No cumple meta": "0",
        }.get(self.predicted_value, self.predicted_value)
        value = self.probabilities.get(key)
        if value is None:
            if self.score is None:
                return None
            return 1 - self.score if key == "0" else self.score
        return Decimal(str(value)).quantize(Decimal("0.0001"))

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=("run", "socio"), name="unique_member_prediction_per_run"),
            models.CheckConstraint(
                condition=Q(score__isnull=True) | (Q(score__gte=0) & Q(score__lte=1)),
                name="prediction_score_between_zero_one",
            ),
        ]
        indexes = [models.Index(fields=("socio", "-created_at"), name="prediction_member_date_idx")]
        verbose_name = "predicción"
        verbose_name_plural = "predicciones"

    def __str__(self):
        return f"{self.socio} · {self.predicted_value} · {self.created_at:%Y-%m-%d}"


class ObservedOutcome(models.Model):
    rule_version = models.CharField("versión de reglas", max_length=40, blank=True)
    evidence = models.JSONField("evidencia de comprobación", default=dict, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="verified_outcomes")
    prediction = models.OneToOneField(Prediction, on_delete=models.PROTECT, related_name="observed_outcome")
    observed_value = models.CharField("resultado observado", max_length=30)
    period_start = models.DateField("inicio del período observado")
    period_end = models.DateField("fin del período observado")
    observed_at = models.DateTimeField("fecha de observación", auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(period_end__gte=F("period_start")), name="observed_period_end_after_start")]
        verbose_name = "resultado real observado"
        verbose_name_plural = "resultados reales observados"

    def __str__(self):
        return f"{self.prediction.socio} · {self.observed_value}"


class RiskEvaluation(models.Model):
    class Level(models.TextChoices):
        HIGH = "high", "Alto"
        MEDIUM = "medium", "Medio"
        LOW = "low", "Bajo"

    socio = models.ForeignKey(Socio, on_delete=models.CASCADE, related_name="risk_evaluations")
    probability = models.DecimalField("probabilidad de abandono", max_digits=5, decimal_places=4)
    level = models.CharField("nivel de riesgo", max_length=8, choices=Level.choices)
    factors = models.JSONField("factores asociados", default=list, blank=True)
    model_version = models.CharField("versión del modelo", max_length=40, blank=True)
    evaluated_at = models.DateTimeField("fecha de evaluación", db_index=True)

    class Meta:
        ordering = ("-evaluated_at",)
        indexes = [models.Index(fields=("socio", "-evaluated_at"), name="risk_member_date_idx")]
        verbose_name = "evaluación de riesgo"
        verbose_name_plural = "evaluaciones de riesgo"

    def __str__(self):
        return f"{self.socio} · {self.get_level_display()} · {self.evaluated_at:%Y-%m-%d}"


class RelationshipDeparture(models.Model):
    """Hecho observado: baja definitiva, distinto de un cambio de plan."""
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="departures")
    effective_on = models.DateField("fecha de baja definitiva")
    reason = models.TextField("motivo y evidencia")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="recorded_departures")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-effective_on", "-pk")
        constraints = [models.UniqueConstraint(fields=("socio", "effective_on"), name="unique_member_departure_day")]
        verbose_name = "baja definitiva observada"
