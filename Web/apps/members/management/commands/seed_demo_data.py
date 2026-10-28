from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.analytics.models import RiskEvaluation
from apps.members.models import Socio


DEMO_ROWS = [
    ("SOC-1042", "Lucía", "Salazar", "smart", "active", 0.78, "high", ["Menos visitas en las últimas 2 semanas", "16 días desde su última visita"], 16),
    ("SOC-0871", "Mateo", "Paredes", "black", "active", 0.71, "high", ["Caída de asistencia", "Sin reservas recientes"], 14),
    ("SOC-1196", "Camila", "Rojas", "black", "debtor", 0.66, "high", ["Dos pagos rechazados en 90 días"], 11),
    ("SOC-0934", "Diego", "Vargas", "smart", "active", 0.48, "medium", ["Frecuencia semanal en descenso"], 6),
    ("SOC-1280", "Valeria", "Mendoza", "smart", "active", 0.41, "medium", ["Menor uso de clases grupales"], 5),
    ("SOC-0751", "Andrés", "Flores", "black", "active", 0.34, "medium", ["Asistencia irregular este mes"], 4),
    ("SOC-1118", "Mariana", "Castro", "smart", "active", 0.18, "low", ["Sin señales relevantes"], 0),
    ("SOC-0612", "Gabriel", "León", "black", "active", 0.12, "low", ["Asistencia estable"], 0),
]


class Command(BaseCommand):
    help = "Carga socios y evaluaciones ficticias para recorrer la primera versión web."

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        now = timezone.now()
        for code, first, last, plan, status, probability, level, factors, days_ago in DEMO_ROWS:
            socio, _ = Socio.objects.update_or_create(
                code=code,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "email": "",
                    "plan": plan,
                    "status": status,
                    "joined_on": today - timedelta(days=240),
                },
            )
            RiskEvaluation.objects.update_or_create(
                socio=socio,
                model_version="demo-v1",
                defaults={
                    "probability": probability,
                    "level": level,
                    "factors": factors,
                    "evaluated_at": now - timedelta(days=days_ago),
                },
            )
        self.stdout.write(self.style.SUCCESS("Se cargaron 8 socios y sus evaluaciones ficticias."))
