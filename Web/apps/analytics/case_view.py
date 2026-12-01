"""Read-only case evaluation using the active inference artifacts."""

from datetime import date, timedelta
from types import SimpleNamespace

import pandas as pd
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render

from apps.members.models import Socio

from .demo_clock import today as domain_today
from .case_technical import technical_details
from .inference import artifact, member_inputs, predict_with_bundle
from .outcomes import HORIZONS, calculate


OBJECTIVES = (
    ("adherence", "Adherencia", 30),
    ("churn", "Abandono", 30),
    ("permanence", "Permanencia", 60),
)

MANUAL_FIELDS = (
    ("edad", int, 14, 75),
    ("antiguedad_dias", int, 30, 2000),
    ("visitas_semana", float, 0, 6),
    ("variacion_visitas", int, -100, 60),
    ("dias_ultima_visita", int, 0, 60),
    ("pagos_rechazados_3m", int, 0, 3),
    ("clases_reservadas_mes", int, 0, 15),
    ("uso_app_mes", int, 0, 30),
    ("reclamos_6m", int, 0, 6),
    ("dias_para_vencimiento", int, -60, 365),
)


def manual_inputs(values):
    raw = {}
    for name, converter, minimum, maximum in MANUAL_FIELDS:
        try:
            value = converter(values.get(name, ""))
        except (TypeError, ValueError):
            raise ValueError(f"Ingresa un valor válido para {name}.") from None
        if not minimum <= value <= maximum:
            raise ValueError(f"{name}: valor permitido entre {minimum} y {maximum}.")
        raw[name] = value
    plan = values.get("plan", "")
    gender = values.get("gender", "")
    if plan not in ("Smart", "Black") or gender not in ("M", "F"):
        raise ValueError("Selecciona un plan y una categoría de género válidos.")
    raw["genero_M"] = int(gender == "M")
    raw["tipo_plan_Smart"] = int(plan == "Smart")
    snapshot = dict(age=raw["edad"], plan_type=plan,
        tenure_days=raw["antiguedad_dias"], visits_per_week=raw["visitas_semana"],
        visit_variation=raw["variacion_visitas"], days_since_last_visit=raw["dias_ultima_visita"],
        rejected_payments_3m=raw["pagos_rechazados_3m"],
        class_reservations_month=raw["clases_reservadas_mes"],
        app_uses_month=raw["uso_app_mes"], complaints_6m=raw["reclamos_6m"],
        membership_days_to_expiry=raw["dias_para_vencimiento"])
    return raw, snapshot


def behavioral_profile(raw):
    """A transparent description of recent activity, never an ML input."""
    visits = raw["visitas_semana"]
    variation = raw["variacion_visitas"]
    days = raw["dias_ultima_visita"]
    if visits == 0 or days >= 21:
        return ("Inactivo reciente", "No registra visitas recientes o lleva al menos 21 días sin ingresar.")
    if variation <= -30:
        return ("En descenso", "Sus visitas bajaron al menos 30 % respecto al período anterior.")
    if variation >= 30:
        return ("En recuperación", "Sus visitas subieron al menos 30 % respecto al período anterior.")
    if visits >= 3:
        return ("Constante", "Promedia al menos 3 visitas semanales sin un cambio brusco de frecuencia.")
    if visits >= 1.5:
        return ("Moderado", "Promedia entre 1,5 y menos de 3 visitas por semana.")
    return ("Ocasional", "Asiste menos de 1,5 veces por semana.")


@login_required
def evaluate_case(request):
    if not (request.user.is_superuser or request.user.role in ("admin", "retention")):
        raise PermissionDenied

    latest_cutoff = domain_today() - timedelta(days=1)
    mode = request.GET.get("mode", "registered")
    if mode not in ("registered", "manual"):
        mode = "registered"
    dni = request.GET.get("dni", "").strip()
    cutoff_text = request.GET.get("cutoff", latest_cutoff.isoformat()).strip()
    context = {"dni": dni, "cutoff": cutoff_text, "latest_cutoff": latest_cutoff,
        "mode": mode, "manual_values": request.GET}
    if mode == "registered" and not dni or mode == "manual" and not request.GET.get("manual_submit"):
        return render(request, "analytics/evaluate_case.html", context)

    try:
        cutoff = date.fromisoformat(cutoff_text)
    except ValueError:
        context["error"] = "Ingresa una fecha de corte válida."
        return render(request, "analytics/evaluate_case.html", context)
    if cutoff > latest_cutoff:
        context["error"] = "El corte no puede ser posterior al último día con datos completos."
        return render(request, "analytics/evaluate_case.html", context)

    socio = None
    manual_data = None
    if mode == "registered":
        socio = Socio.objects.filter(dni=dni).first()
        if socio is None:
            context["error"] = "No se encontró un socio con ese DNI."
            return render(request, "analytics/evaluate_case.html", context)
        context["case_title"] = f"{socio.first_name} {socio.last_name}"
    else:
        try:
            manual_data = manual_inputs(request.GET)
        except ValueError as exc:
            context["error"] = str(exc)
            return render(request, "analytics/evaluate_case.html", context)
        context["case_title"] = "Escenario hipotético sin socio registrado"
        profile_name, profile_reason = behavioral_profile(manual_data[0])
        context["behavioral_profile"] = {"name": profile_name, "reason": profile_reason}

    context.update(socio=socio, cutoff=cutoff, evaluations=[])
    start = cutoff - timedelta(days=29)
    for objective, title, horizon in OBJECTIVES:
        row = {"title": title, "horizon": horizon, "observed_end": cutoff + timedelta(days=horizon)}
        try:
            path, version, bundle = artifact(objective)
            columns = bundle["columnas"]
            if manual_data:
                raw, snapshot = manual_data
                raw = {name: raw[name] for name in columns}
                snapshot = dict(snapshot)
                if "dias_para_vencimiento" not in columns:
                    snapshot.pop("membership_days_to_expiry")
            else:
                raw, snapshot = member_inputs(
                    socio, start, cutoff, bundle.get("input_limits"),
                    include_membership_expiry="dias_para_vencimiento" in columns,
                )
            if set(raw) != set(columns):
                raise ValueError("Las variables del socio no coinciden con el modelo activo.")
            frame = pd.DataFrame([raw], columns=columns)
            labels, probabilities = predict_with_bundle(bundle, frame)
            label = labels[0]
            mapping = {str(key): float(value) for key, value in zip(bundle["modelo"].classes_, probabilities[0])}
            if objective == "adherence":
                result = str(label)
                probability = mapping[result]
            elif objective == "churn":
                result = "Abandona" if int(label) else "No abandona"
                probability = mapping[str(int(label))]
            else:
                result = "Cumple meta" if int(label) else "No cumple meta"
                probability = mapping[str(int(label))]
            row.update(
                result=result, probability=round(probability * 100, 1),
                churn_probability=round(mapping["1"] * 100, 1) if objective == "churn" else None,
                churn_risk=("Alto" if mapping["1"] >= .6 else "Medio" if mapping["1"] >= .3 else "Bajo") if objective == "churn" else None,
                snapshot=snapshot, dataset=bundle.get("dataset_version", "Simulado"), version=version,
                technical=technical_details(bundle, objective, mapping),
            )
            if manual_data:
                row["observation"] = "Caso hipotético: no existe un resultado observado ni se guarda como predicción oficial."
            elif row["observed_end"] >= domain_today():
                row["observation"] = "Pendiente: el período futuro aún no termina."
            else:
                case = SimpleNamespace(
                    socio=socio,
                    feature_snapshot=SimpleNamespace(cutoff_date=cutoff),
                    run=SimpleNamespace(objective=objective),
                )
                try:
                    observed, evidence = calculate(case)
                    row.update(observed=observed, correct=result == observed, evidence=evidence)
                except ValueError as exc:
                    row["observation"] = f"No se pudo comprobar: {exc}"
        except (FileNotFoundError, KeyError, ValueError, RuntimeError) as exc:
            row["error"] = str(exc)
        context["evaluations"].append(row)

    return render(request, "analytics/evaluate_case.html", context)
