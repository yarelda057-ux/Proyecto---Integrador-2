from datetime import timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from apps.analytics.models import RiskEvaluation
from apps.members.models import Membership, Plan, Socio


DEMO_ROWS = [
    ("70000001", "Lucía", "Salazar", "smart", "active", 0.78, "high", ["Menos visitas en las últimas 2 semanas", "16 días desde su última visita"], 16),
    ("70000002", "Mateo", "Paredes", "black", "active", 0.71, "high", ["Caída de asistencia", "Sin reservas recientes"], 14),
    ("70000003", "Camila", "Rojas", "black", "debtor", 0.66, "high", ["Dos pagos rechazados en 90 días"], 11),
    ("70000004", "Diego", "Vargas", "smart", "active", 0.48, "medium", ["Frecuencia semanal en descenso"], 6),
    ("70000005", "Valeria", "Mendoza", "smart", "active", 0.41, "medium", ["Menor uso de clases grupales"], 5),
    ("70000006", "Andrés", "Flores", "black", "active", 0.34, "medium", ["Asistencia irregular este mes"], 4),
    ("70000007", "Mariana", "Castro", "smart", "active", 0.18, "low", ["Sin señales relevantes"], 0),
    ("70000008", "Gabriel", "León", "black", "active", 0.12, "low", ["Asistencia estable"], 0),
]


class Command(BaseCommand):
    help = "Carga socios y evaluaciones ficticias para recorrer la primera versión web."

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        now = timezone.now()
        plans = {
            "smart": Plan.objects.get_or_create(
                name="Smart", defaults={"target_months": 8}
            )[0],
            "black": Plan.objects.get_or_create(
                name="Black", defaults={"target_months": 19}
            )[0],
        }
        for dni, first, last, plan_code, old_status, probability, level, factors, days_ago in DEMO_ROWS:
            socio_status = Socio.Status.INACTIVE if old_status == "cancelled" else Socio.Status.ACTIVE
            membership_status = {
                "active": Membership.Status.ACTIVE,
                "debtor": Membership.Status.ACTIVE,
                "frozen": Membership.Status.FROZEN,
                "cancelled": Membership.Status.CANCELLED,
            }[old_status]
            joined_on = today - timedelta(days=240)
            socio = Socio.objects.filter(dni=dni).first()
            if socio is None:
                # Reutiliza filas de demostración creadas antes de incorporar DNI.
                socio = Socio.objects.filter(
                    dni__isnull=True, first_name=first, last_name=last
                ).first()
            created = socio is None
            if created:
                socio = Socio.objects.create(
                    dni=dni,
                    first_name=first,
                    last_name=last,
                    email="",
                    date_of_birth=today - timedelta(days=30 * 365),
                    gender=Socio.Gender.UNSPECIFIED,
                    status=socio_status,
                    joined_on=joined_on,
                )
            if not created:
                socio.dni = dni
                socio.first_name = first
                socio.last_name = last
                socio.email = ""
                socio.date_of_birth = socio.date_of_birth or today - timedelta(days=30 * 365)
                socio.gender = socio.gender or Socio.Gender.UNSPECIFIED
                socio.status = socio_status
                socio.save(update_fields=("first_name", "last_name", "email", "date_of_birth", "gender", "status"))
            Membership.objects.update_or_create(
                socio=socio,
                start_date=joined_on,
                defaults={
                    "plan": plans[plan_code],
                    "end_date": today if membership_status == Membership.Status.CANCELLED else None,
                    "status": membership_status,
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
