"""Reglas de resultados FUTUROS. Nunca se usan como variables de inferencia."""
from datetime import timedelta
from django.db import transaction
from django.db.models.functions import TruncDate
from django.utils import timezone
from apps.members.models import GymAttendance, Membership, PlanChange
from .models import ObservedOutcome, RelationshipDeparture
from .demo_clock import today as domain_today

RULE_VERSION = "future-30-60-v1"
HORIZONS = {"adherence": 30, "churn": 30, "permanence": 60}
EVIDENCE_LABELS = {
    "cutoff": "Fecha de corte de los datos de entrada",
    "horizon_days": "Días del período observado",
    "distinct_attendance_days": "Días distintos con ingreso",
    "departure_ids": "Registros de baja definitiva",
    "paid_intervals": "Períodos cubiertos por membresías pagadas",
    "membership_on_last_day": "Membresía vigente al cierre",
    "days_without_membership_at_end": "Días sin membresía al cierre",
    "longest_membership_gap_days": "Mayor intervalo sin membresía (días)",
    "records_complete_confirmed": "Registros completos confirmados",
    "verified_on": "Fecha de comprobación",
    "model_compatible_at_verification": "Modelo compatible con las reglas al comprobar",
}

def readable_evidence(evidence):
    result = []
    for key, value in evidence.items():
        if isinstance(value, bool):
            value = "Sí" if value else "No"
        elif key == "paid_intervals":
            value = "; ".join(f"{a} a {b}" for a, b in value) or "Sin períodos pagados"
        elif isinstance(value, list):
            value = ", ".join(str(item) for item in value)
        result.append((EVIDENCE_LABELS.get(key, key), value))
    return result

def window(prediction):
    cutoff = prediction.feature_snapshot.cutoff_date
    return cutoff + timedelta(days=1), cutoff + timedelta(days=HORIZONS[prediction.run.objective])

def compatibility(prediction):
    # Only an explicitly trained target policy permits accuracy comparison.
    return prediction.run.model.metrics.get("outcome_rule_version") == RULE_VERSION

def outcome_status(prediction, today=None):
    start, end = window(prediction)
    today = today or domain_today()
    info = dict(start=start, end=end, value="—", comparison="—", evidence=[], saved=False)
    if end >= today:
        return dict(info, status="Pendiente de comprobar", detail="El período de observación aún no terminó.")
    try:
        outcome = prediction.observed_outcome
    except ObservedOutcome.DoesNotExist:
        return dict(info, status="Pendiente de comprobar", detail="El período terminó; falta calcular y comparar el resultado observado.")
    info.update(value=outcome.observed_value, evidence=readable_evidence(outcome.evidence), saved=True)
    if outcome.rule_version != RULE_VERSION:
        return dict(info, status="Registro anterior", detail="Se conserva el resultado manual o de reglas anteriores; no se incluye en métricas.")
    if not compatibility(prediction):
        return dict(info, status="Comprobado · modelo anterior", comparison="No comparable",
            detail="El modelo no acredita entrenamiento con estas reglas. Este resultado no demuestra su precisión.")
    info["comparison"] = "Acierto" if prediction.predicted_value == outcome.observed_value else "Error"
    return dict(info, status="Comprobado", detail="Comparación con el resultado observado.")

def coverage(socio, end):
    """Reconstruye períodos pagados, independientemente del estado vigente hoy."""
    intervals = []
    issues = []
    for membership in Membership.objects.filter(socio=socio, start_date__lte=end).prefetch_related("payments"):
        payments = [p for p in membership.payments.all() if p.status == "paid" and p.paid_on <= end]
        if not payments:
            # A paid-status row without its payment is missing evidence, not a known lapse.
            if membership.status in ("active", "expired", "prepaid", "frozen"):
                issues.append("Membresía pagada sin pago confirmado asociado.")
            continue
        paid_on = min(p.paid_on for p in payments)
        begin = max(membership.start_date, paid_on)
        finish = min(membership.end_date or end, end)
        if membership.status == "cancelled":
            change = PlanChange.objects.filter(previous_membership=membership).order_by("effective_on").first()
            departure = RelationshipDeparture.objects.filter(socio=socio, effective_on__gte=begin).order_by("effective_on").first()
            if change:
                finish = min(finish, change.effective_on - timedelta(days=1))
            elif departure:
                finish = min(finish, departure.effective_on - timedelta(days=1))
            else:
                issues.append("Membresía cancelada sin fecha de cambio de plan ni baja definitiva documentada.")
                continue
        if finish >= begin:
            intervals.append((begin, finish))
    return intervals, issues

def calculate(prediction):
    start, end = window(prediction)
    objective = prediction.run.objective
    evidence = {"cutoff": prediction.feature_snapshot.cutoff_date.isoformat(), "horizon_days": HORIZONS[objective]}
    if objective == "adherence":
        count = (GymAttendance.objects.filter(socio=prediction.socio)
            .annotate(day=TruncDate("checked_in_at", tzinfo=timezone.get_default_timezone()))
            .filter(day__gte=start, day__lte=end).order_by().values("day").distinct().count())
        evidence["distinct_attendance_days"] = count
        return ("Alta" if count >= 15 else "Media" if count >= 7 else "Baja"), evidence
    departures = RelationshipDeparture.objects.filter(socio=prediction.socio, effective_on__range=(start, end))
    if departures.exists():
        evidence["departure_ids"] = list(departures.values_list("pk", flat=True))
        return ("Abandona" if objective == "churn" else "No cumple meta"), evidence
    intervals, issues = coverage(prediction.socio, end)
    if issues:
        raise ValueError(" ".join(sorted(set(issues))))
    evidence["paid_intervals"] = [[a.isoformat(), b.isoformat()] for a, b in intervals]
    def covered(day):
        return any(a <= day <= b for a, b in intervals)
    final_covered = covered(end)
    evidence["membership_on_last_day"] = final_covered
    if objective == "churn":
        last = max((b for a, b in intervals if b < end), default=None)
        if not final_covered and last is None:
            raise ValueError("No existe evidencia de una membresía pagada anterior para establecer su vencimiento.")
        gap = 0 if final_covered else (end - last).days
        evidence["days_without_membership_at_end"] = gap
        return ("Abandona" if gap > 7 else "No abandona"), evidence
    # Include days before the window in a gap crossing the cutoff.
    last_before = max((b for a, b in intervals if b < start), default=None)
    gap = (start - last_before).days - 1 if last_before else 0
    longest = 0
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        gap = 0 if covered(day) else gap + 1
        longest = max(longest, gap)
    evidence["longest_membership_gap_days"] = longest
    return ("Cumple meta" if final_covered and longest <= 7 else "No cumple meta"), evidence

@transaction.atomic
def verify(prediction, user, records_complete=False, today=None):
    today = today or domain_today()
    start, end = window(prediction)
    if prediction.run.status != "completed" or prediction.run.is_archived:
        raise ValueError("Solo se comprueban ejecuciones completadas y no archivadas.")
    if prediction.feature_snapshot.socio_id != prediction.socio_id or prediction.run.period_end != prediction.feature_snapshot.cutoff_date:
        raise ValueError("La ficha y el corte de la ejecución no coinciden.")
    if end >= today:
        raise ValueError("Pendiente de comprobar: aún no terminó el período completo.")
    existing = ObservedOutcome.objects.filter(prediction=prediction).first()
    if existing:
        return existing, False  # Historical observations are not silently overwritten.
    if not records_complete:
        raise ValueError("Confirma que están registrados todos los ingresos, pagos, membresías y bajas del período.")
    value, evidence = calculate(prediction)
    evidence.update(records_complete_confirmed=True, verified_on=today.isoformat(),
                    model_compatible_at_verification=compatibility(prediction))
    return ObservedOutcome.objects.get_or_create(prediction=prediction, defaults=dict(
        observed_value=value, period_start=start, period_end=end, rule_version=RULE_VERSION,
        evidence=evidence, verified_by=user))
