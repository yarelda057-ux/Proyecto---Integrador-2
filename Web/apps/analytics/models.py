from django.db import models
from apps.members.models import Socio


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
        return f"{self.socio.code} · {self.get_level_display()} · {self.evaluated_at:%Y-%m-%d}"
