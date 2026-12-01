import csv
import logging
from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import render,redirect,get_object_or_404
from .inference import candidates,execute,period
from .models import Prediction, PredictionRun
from apps.dashboard.pagination import pagination_context

OBJECTIVES={"adherencia":("adherence","Adherencia"),"permanencia":("permanence","Permanencia"),"abandono":("churn","Abandono")}

@login_required
def prediction_page(request,slug):
    if not (request.user.is_superuser or request.user.role in ("admin","retention")):
        raise PermissionDenied
    objective,title=OBJECTIVES[slug]
    can_run=request.user.is_superuser or request.user.role=="admin"
    if request.method=="POST":
        if not can_run: raise PermissionDenied
        try:
            run=execute(objective,request.user)
            messages.success(request,f"Ejecución disponible: {run.completed_count} socios · modelo {run.model.dataset_version or run.model.version}.")
            return redirect(request.path+"?run="+str(run.pk))
        except (ValueError,FileNotFoundError) as exc:
            messages.error(request,str(exc))
        except Exception:
            logging.getLogger(__name__).exception("Error de inferencia")
            messages.error(request,"No se pudo ejecutar el modelo. Revisa las dependencias y el archivo entrenado.")
        return redirect(request.path)
    runs=PredictionRun.objects.filter(objective=objective,is_archived=False).select_related("model").order_by("-period_end","-created_at")
    run=get_object_or_404(runs,pk=request.GET["run"]) if request.GET.get("run") else runs.filter(status="completed").first()
    results=run.predictions.select_related("socio","feature_snapshot") if run else Prediction.objects.none()
    result_options=list(run.predictions.order_by().values_list("predicted_value",flat=True).distinct()) if run else []
    query=request.GET.get("q", "").strip()
    for term in query.split():
        results=results.filter(Q(socio__dni__icontains=term) | Q(socio__first_name__icontains=term) | Q(socio__last_name__icontains=term))
    result_filter=request.GET.get("result", "")
    if result_filter in result_options:
        results=results.filter(predicted_value=result_filter)
    risk_filter=request.GET.get("risk", "")
    if objective=="churn" and risk_filter in ("high", "medium", "low"):
        results=results.filter(risk_level=risk_filter)
    order=request.GET.get("order", "newest")
    if order not in ("newest", "oldest"):
        order="newest"
    results=results.order_by("pk" if order=="oldest" else "-pk")
    if request.GET.get("export")=="csv" and run:
        response=HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"]=f'attachment; filename="{slug}-{run.pk}.csv"'
        response.write(chr(0xfeff))
        writer=csv.writer(response)
        writer.writerow(["DNI","Socio","Resultado","Probabilidad del resultado predicho (0-1)","Nivel de riesgo","Corte"])
        for r in results:
            name=f"{r.socio.first_name} {r.socio.last_name}"
            if name.startswith(("=","+","-","@")): name="'"+name
            writer.writerow([r.socio.dni,name,r.predicted_value,r.predicted_probability,r.get_risk_level_display(),r.feature_snapshot.cutoff_date])
        return response
    page=Paginator(results,30).get_page(request.GET.get("page"))
    eligible,excluded=candidates(objective=objective)
    counts=list(run.predictions.values("predicted_value").annotate(total=Count("pk"))) if run else []
    total=run.completed_count if run else 0
    for item in counts: item["percent"]=round(item["total"]*100/total) if total else 0
    start,end=period()
    evaluation_rows=[]
    evaluation=run.model.metrics if run else {}
    if evaluation.get("outcome_rule_version")=="future-30-60-v1":
        for label in evaluation.get("classes",[]):
            item=evaluation.get("classification_report",{}).get(str(label),{})
            name=str(label)
            if objective=="churn": name="Abandona" if str(label)=="1" else "No abandona"
            elif objective=="permanence": name="Continúa a 60 días" if str(label)=="1" else "No continúa a 60 días"
            evaluation_rows.append(dict(label=name,precision=100*item.get("precision",0),
                recall=100*item.get("recall",0),support=int(item.get("support",0))))
    export_params=request.GET.copy()
    export_params.pop("page", None)
    export_params.pop("export", None)
    if run:
        export_params["run"]=str(run.pk)
    return render(request,"analytics/predictions.html",dict(title=title,slug=slug,can_run=can_run,
        demo_mode=Path(settings.DATABASES["default"]["NAME"]).name=="db_demostracion_gradual.sqlite3",
        eligible_count=len(eligible),eligible=[item[0] for item in eligible],excluded=excluded,run=run,runs=runs[:30],page=page,
        query=query,result_filter=result_filter,result_options=result_options,risk_filter=risk_filter,order=order,
        export_query=export_params.urlencode(),**pagination_context(request,page),
        counts=counts,start=start,end=end,objective=objective,
        evaluation_rows=evaluation_rows,evaluation_accuracy=100*evaluation.get("accuracy",0),
        evaluation_f1=evaluation.get("f1_macro",0),future_rules=bool(run and run.model.metrics.get("outcome_rule_version")=="future-30-60-v1")))



