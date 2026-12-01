"""Inference from trusted project artifacts; never trains models on web requests."""
import hashlib
import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from apps.members.models import Socio
from apps.members.purchase_forms import add_months
from .models import MLModel, FeatureSnapshot, PredictionRun, Prediction
from .demo_clock import today as domain_today

V2_FILES = {
    "adherence": "modelo_adherencia_v2.joblib",
    "churn": "modelo_abandono_v2.joblib",
    "permanence": "modelo_permanencia_v2.joblib",
}

ARTIFACTS = {
    "adherence": ("modelo_oe1_adherencia.pkl", "Árbol de decisión"),
    "permanence": ("modelo_oe2_permanencia.pkl", "Regresión logística"),
    "churn": ("modelo_oe4_abandono.pkl", "Random Forest"),
}

def period(as_of=None):
    end = (as_of or domain_today()) - timedelta(days=1)
    return end - timedelta(days=29), end

def normalized_metrics(bundle):
    """Expose the v2 held-out test report through the existing prediction page."""
    metrics = bundle.get("metrics", {})
    if "prueba" not in metrics:
        return metrics
    report = metrics["prueba"]
    classes = report["etiquetas_matriz"]
    by_class = report["metricas_por_clase"]
    return {
        "outcome_rule_version": bundle["outcome_rule_version"],
        "accuracy": report["exactitud"],
        "f1_macro": report["f1_macro"],
        "train_accuracy": metrics["entrenamiento"]["exactitud"],
        "baseline_accuracy": report["baseline_clase_mayoritaria"]["exactitud"],
        "confusion_matrix": report["matriz_confusion"],
        "sample_count": sum(report["distribucion_real"].values()),
        "classes": classes,
        "classification_report": {
            label: {
                "precision": by_class[label]["precision"],
                "recall": by_class[label]["recall"],
                "support": by_class[label]["soporte"],
            }
            for label in classes
        },
        "source": "Evaluación separada con datos simulados v2",
    }


def predict_with_bundle(bundle, frame):
    """Apply the same binary threshold selected during v2 validation."""
    model = bundle["modelo"]
    probabilities = model.predict_proba(frame)
    threshold = bundle.get("decision_threshold")
    if threshold is None:
        return model.predict(frame), probabilities
    classes = list(model.classes_)
    positive = classes.index(1)
    labels = [1 if row[positive] >= threshold else 0 for row in probabilities]
    return labels, probabilities


def artifact(objective):
    import joblib
    base = Path(settings.BASE_DIR).parent / "avance3_ml"
    v2_manifest = base / "futuro_v2" / "manifest.json"
    demo_v3_manifest = base / "futuro_demo_v3" / "manifest.json"
    demo_v4_manifest = base / "futuro_demo_v4" / "manifest.json"
    v1_manifest = base / "futuro_v1" / "manifest.json"
    if objective in ("adherence", "churn"):
        import sklearn
        if sklearn.__version__ != "1.7.2":
            raise RuntimeError("Los modelos de demostración requieren scikit-learn 1.7.2.")
        selected_manifest = demo_v4_manifest if objective == "churn" else demo_v3_manifest
        manifest = json.loads(selected_manifest.read_text(encoding="utf-8"))
        if manifest.get("rule_version") != "future-30-60-v1":
            raise ValueError("Las reglas del modelo de demostración no coinciden con el sistema.")
        entry = manifest["models"][objective]
        path = selected_manifest.parent / entry["file"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError("El modelo de demostración no coincide con su manifiesto.")
    elif v2_manifest.exists():
        import sklearn
        manifest = json.loads(v2_manifest.read_text(encoding="utf-8"))
        if manifest.get("outcome_rule_version") != "future-30-60-v1":
            raise ValueError("Las reglas del modelo v2 no coinciden con las del sistema.")
        filename = V2_FILES[objective]
        entry = next((item for item in manifest["archivos"] if item["archivo"] == filename), None)
        if entry is None:
            raise ValueError(f"Falta {filename} en el manifiesto v2.")
        path = v2_manifest.parent / filename
        if sklearn.__version__ != "1.7.2":
            raise RuntimeError("El modelo v2 requiere scikit-learn 1.7.2. Actualiza el entorno con requirements.txt.")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry["sha256"] or path.stat().st_size != entry["bytes"]:
            raise ValueError("El modelo v2 no coincide con el manifiesto de entrenamiento.")
    elif v1_manifest.exists():
        entry = json.loads(v1_manifest.read_text(encoding="utf-8"))["models"][objective]
        path = v1_manifest.parent / entry["file"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError("El modelo no coincide con su manifiesto de entrenamiento.")
    else:
        path = base / "modelos" / ARTIFACTS[objective][0]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    bundle = joblib.load(path)
    bundle = {**bundle, "metrics": normalized_metrics(bundle)}
    return path, digest[:16], bundle

def member_inputs(socio, start, end, limits=None, include_membership_expiry=False):
    if socio.joined_on > start:
        raise ValueError("Aún no tiene 30 días completos de historial.")
    if not socio.date_of_birth:
        raise ValueError("Falta fecha de nacimiento.")
    age = end.year-socio.date_of_birth.year-((end.month,end.day)<(socio.date_of_birth.month,socio.date_of_birth.day))
    if not 14 <= age <= 75:
        raise ValueError("Edad fuera del rango de entrenamiento (14–75).")
    if socio.gender not in ("M","F"):
        raise ValueError("El modelo actual solo admite las categorías M/F del entrenamiento.")
    membership = socio.memberships.filter(start_date__lte=end).exclude(status__in=["pending","cancelled"]).select_related("plan").order_by("-start_date").first()
    if not membership or membership.plan.name not in ("Smart","Black"):
        raise ValueError("Falta un plan Smart o Black registrado para el período.")
    app = socio.daily_app_usage.filter(day__range=(start,end))
    if app.count() != 30:
        raise ValueError("Falta registro diario de uso de app en la ventana de 30 días (0 es válido).")
    app_count = app.aggregate(total=Sum("usage_count"))["total"] or 0
    visits = socio.attendances.filter(checked_in_at__date__range=(start,end)).values("checked_in_at__date").distinct().count()
    previous = start-timedelta(days=30)
    old = socio.attendances.filter(checked_in_at__date__gte=previous,checked_in_at__date__lt=start).values("checked_in_at__date").distinct().count()
    variation = round((visits-old)/old*100) if old else (60 if visits else 0)
    last = socio.attendances.filter(checked_in_at__date__lte=end).order_by("-checked_in_at").first()
    days = (end-timezone.localdate(last.checked_in_at)).days if last else (end-socio.joined_on).days
    rejects = socio.payments.filter(status="rejected",paid_on__gte=end-timedelta(days=89),paid_on__lte=end).count()
    reservations = socio.class_reservations.filter(session__starts_at__date__range=(start,end)).exclude(status="cancelled").count()
    complaints = socio.complaints.filter(created_at__date__gte=end-timedelta(days=179),created_at__date__lte=end).count()
    raw = dict(edad=age,antiguedad_dias=(end-socio.joined_on).days,visitas_semana=round(visits/4.3,1),
        variacion_visitas=max(-100,min(60,variation)),dias_ultima_visita=days,pagos_rechazados_3m=rejects,
        clases_reservadas_mes=reservations,uso_app_mes=app_count,reclamos_6m=complaints,
        genero_M=int(socio.gender=="M"),tipo_plan_Smart=int(membership.plan.name=="Smart"))
    if include_membership_expiry:
        if not membership.payments.filter(status="paid", paid_on__lte=end).exists():
            raise ValueError("La membresía elegida no tiene pago aprobado al corte.")
        raw["dias_para_vencimiento"] = (membership.end_date-end).days
    # Do not silently invent or truncate source records outside the training domain.
    limits = limits or {"antiguedad_dias":1099,"visitas_semana":6,"dias_ultima_visita":60,
        "pagos_rechazados_3m":3,"clases_reservadas_mes":15,"uso_app_mes":30,"reclamos_6m":6}
    for key, limit in limits.items():
        # v2 stores observed training statistics, not validity bounds. Newer
        # members can legitimately exceed those observed ages and tenures.
        if isinstance(limit, dict):
            continue
        if raw[key] > limit:
            raise ValueError(f"{key}: supera el rango entrenado ({limit}).")
    snapshot = dict(age=age,gender=socio.gender,plan_type=membership.plan.name,
        available_history_days=(end-socio.joined_on).days,tenure_days=raw["antiguedad_dias"],
        visits_per_week=raw["visitas_semana"],visit_variation=raw["variacion_visitas"],
        days_since_last_visit=days,rejected_payments_3m=rejects,class_reservations_month=reservations,
        app_uses_month=app_count,complaints_6m=complaints)
    if include_membership_expiry:
        snapshot["membership_days_to_expiry"] = raw["dias_para_vencimiento"]
    return raw, snapshot

def candidates(as_of=None, objective="adherence", member_ids=None):
    start,end=period(as_of)
    eligible,excluded=[],[]
    _, _, bundle = artifact(objective)
    people = Socio.activos.filter(status="active")
    if member_ids is not None:
        people = people.filter(pk__in=member_ids)
    for socio in people:
        try:
            raw,snapshot=member_inputs(socio,start,end,bundle.get("input_limits"),
                include_membership_expiry="dias_para_vencimiento" in bundle["columnas"])
            eligible.append((socio,raw,snapshot))
        except ValueError as exc:
            excluded.append({"socio":socio,"reason":str(exc)})
    return eligible,excluded

def execute(objective,user,as_of=None,member_ids=None):
    from .job_lock import job_lock
    if objective not in ARTIFACTS: raise ValueError("Objetivo desconocido.")
    start,end=period(as_of)
    _,model_version,_=artifact(objective)
    with job_lock(f"prediction-{objective}-{end.isoformat()}"):
        previous=PredictionRun.objects.filter(objective=objective,period_end=end,is_archived=False)
        completed=previous.filter(status="completed",model__version=model_version).order_by("-pk").first()
        if completed: return completed
        retry=previous.filter(status__in=["failed","running","pending"],model__version=model_version).order_by("-pk").first()
        if retry and retry.predictions.exists():
            raise ValueError("La ejecución incompleta contiene resultados; requiere revisión antes de reintentar.")
        with transaction.atomic():
            run=_execute(objective,user,as_of,member_ids,retry)
            # Keep the prior model's run for audit, but show only the new
            # completed version as the active result for this cutoff.
            previous.exclude(pk=run.pk).update(is_archived=True)
        return run


def _execute(objective,user,as_of=None,member_ids=None,retry=None):
    import joblib
    import pandas as pd
    name,algorithm=ARTIFACTS[objective]
    path,digest,bundle=artifact(objective)
    model,columns=bundle["modelo"],bundle["columnas"]
    eligible,excluded=candidates(as_of,objective,member_ids)
    if not eligible:
        raise ValueError("No hay socios con datos completos para este período.")
    if set(columns)!=set(eligible[0][1]):
        raise ValueError("Las variables del archivo entrenado no coinciden con la integración.")
    meta,_=MLModel.objects.get_or_create(objective=objective,version=digest,defaults={
        "algorithm":algorithm,"artifact_path":str(path),"dataset_version":bundle.get("dataset_version","simulado-avance3"),
        "metrics":bundle.get("metrics",{}),
    })
    start,end=period(as_of)
    values=dict(objective=objective,model=meta,requested_by=user,status="running",
        period_start=start,period_end=end,requested_count=len(eligible)+len(excluded),
        completed_count=0,started_at=timezone.now(),finished_at=None,error_message="")
    if retry:
        run=retry
        for key,value in values.items(): setattr(run,key,value)
        run.save()
    else:
        run=PredictionRun.objects.create(**values)
    try:
        frame=pd.DataFrame([raw for _,raw,_ in eligible],columns=columns)
        labels,probabilities=predict_with_bundle(bundle,frame)
        with transaction.atomic():
            for (socio,raw,values),label,probs in zip(eligible,labels,probabilities):
                version="r30-"+hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()[:12]
                snapshot,_=FeatureSnapshot.objects.get_or_create(socio=socio,cutoff_date=end,feature_version=version,defaults=values)
                mapping={str(k):float(v) for k,v in zip(model.classes_,probs)}
                if objective=="adherence":
                    text=str(label); score=mapping[text]; risk=""
                else:
                    score=mapping["1"]
                    text=("Abandona" if int(label) else "No abandona") if objective=="churn" else ("Cumple meta" if int(label) else "No cumple meta")
                    risk=("high" if score>=.6 else "medium" if score>=.3 else "low") if objective=="churn" else ""
                Prediction.objects.create(run=run,socio=socio,feature_snapshot=snapshot,predicted_value=text,
                    score=Decimal(str(score)).quantize(Decimal(".0001")),probabilities=mapping,risk_level=risk)
            run.status="completed"; run.completed_count=len(eligible); run.finished_at=timezone.now()
            run.save()
    except Exception:
        run.status="failed"; run.finished_at=timezone.now(); run.error_message="No se pudo completar la inferencia. Revisar compatibilidad del modelo y datos."
        run.save()
        raise
    return run
