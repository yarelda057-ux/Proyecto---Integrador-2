from django.conf import settings
from django.db import models
from apps.analytics.models import RiskEvaluation
from apps.analytics.models import Prediction
from apps.members.models import Socio


class RetentionAction(models.Model):
    class Type(models.TextChoices):
        CALL = "call", "Llamada"
        MESSAGE = "message", "Mensaje"
        BENEFIT = "benefit", "Beneficio"
        CLASS_INVITATION = "class_invitation", "Invitación a clase"

    class Result(models.TextChoices):
        CONTACTED = "contacted", "Contactado · requiere seguimiento"
        NO_ANSWER = "no_answer", "Sin respuesta"
        RETAINED = "retained", "Socio retenido"
        DECLINED = "declined", "No acepta la propuesta"

    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="retention_actions")
    evaluation = models.ForeignKey(RiskEvaluation, on_delete=models.SET_NULL, null=True, blank=True, related_name="actions")
    prediction = models.ForeignKey(Prediction, on_delete=models.SET_NULL, null=True, blank=True, related_name="retention_actions")
    action_type = models.CharField("tipo de acción", max_length=20, choices=Type.choices)
    result = models.CharField("resultado", max_length=20, choices=Result.choices)
    note = models.TextField("nota de seguimiento", blank=True)
    next_follow_up = models.DateField("próximo seguimiento", null=True, blank=True)
    responsible = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="retention_actions")
    created_at = models.DateTimeField("fecha de registro", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "acción de retención"
        verbose_name_plural = "acciones de retención"

    def __str__(self):
        return f"{self.socio} · {self.get_action_type_display()} · {self.created_at:%Y-%m-%d}"
