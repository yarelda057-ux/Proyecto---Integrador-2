from django.db import models


class Socio(models.Model):
    class Plan(models.TextChoices):
        SMART = "smart", "Smart"
        BLACK = "black", "Black"

    class Status(models.TextChoices):
        ACTIVE = "active", "Activo"
        DEBTOR = "debtor", "Deudor"
        FROZEN = "frozen", "Congelado"
        CANCELLED = "cancelled", "Cancelado"

    code = models.CharField("código", max_length=20, unique=True)
    first_name = models.CharField("nombres", max_length=100)
    last_name = models.CharField("apellidos", max_length=100)
    email = models.EmailField("correo", blank=True)
    plan = models.CharField("plan", max_length=10, choices=Plan.choices)
    status = models.CharField("estado", max_length=12, choices=Status.choices, default=Status.ACTIVE)
    joined_on = models.DateField("fecha de afiliación")
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        ordering = ("last_name", "first_name")
        verbose_name = "socio"
        verbose_name_plural = "socios"

    def __str__(self):
        return f"{self.code} · {self.first_name} {self.last_name}"
