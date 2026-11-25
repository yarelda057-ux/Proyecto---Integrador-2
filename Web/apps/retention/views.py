from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from apps.accounts.decorators import roles_required
from apps.accounts.models import StaffUser
from apps.analytics.models import RiskEvaluation
from apps.analytics.selectors import socios_with_latest_risk
from apps.members.models import Socio
from .forms import RetentionActionForm
from .models import RetentionAction


@roles_required(StaffUser.Role.RECEPTION, StaffUser.Role.RETENTION, StaffUser.Role.ADMIN)
def risk_list(request):
    socios = socios_with_latest_risk(Socio.activos.all()).exclude(latest_evaluation_id__isnull=True)
    query = request.GET.get("q", "").strip()
    level = request.GET.get("level", "").strip()
    if query:
        socios = socios.filter(Q(dni__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query))
    if level in RiskEvaluation.Level.values:
        socios = socios.filter(latest_level=level)
    socios = socios.order_by("-latest_probability", "last_name", "first_name")
    return render(request, "retention/risk_list.html", {"socios": socios, "query": query, "level": level})


@roles_required(StaffUser.Role.RETENTION, StaffUser.Role.ADMIN)
def action_list(request):
    actions = RetentionAction.objects.select_related("socio", "responsible", "evaluation")
    return render(request, "retention/action_list.html", {"actions": actions})


@roles_required(StaffUser.Role.RETENTION, StaffUser.Role.ADMIN)
def action_create(request):
    initial = {}
    socio_id = request.GET.get("socio")
    if socio_id:
        initial["socio"] = get_object_or_404(Socio.activos.all(), pk=socio_id).pk
    form = RetentionActionForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        action = form.save(commit=False)
        action.responsible = request.user
        action.prediction = action.socio.predictions.filter(run__objective="churn", run__status="completed",run__is_archived=False).order_by("-feature_snapshot__cutoff_date", "-created_at", "-pk").first()
        action.save()
        messages.success(request, "La acción de retención quedó registrada.")
        return redirect("retention:action_list")
    return render(request, "retention/action_form.html", {"form": form})

