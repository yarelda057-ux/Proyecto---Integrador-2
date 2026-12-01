from datetime import date
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from apps.accounts.decorators import roles_required
from apps.accounts.models import StaffUser
from apps.analytics.models import RiskEvaluation
from apps.analytics.selectors import socios_with_latest_risk
from apps.members.models import Socio
from apps.dashboard.pagination import pagination_context
from .forms import RetentionActionForm
from .models import RetentionAction


@roles_required(StaffUser.Role.RECEPTION, StaffUser.Role.RETENTION, StaffUser.Role.ADMIN)
def risk_list(request):
    socios = socios_with_latest_risk(Socio.activos.all()).exclude(latest_evaluation_id__isnull=True)
    query = request.GET.get("q", "").strip()
    level = request.GET.get("level", "").strip()
    for term in query.split():
        socios = socios.filter(Q(dni__icontains=term) | Q(first_name__icontains=term) | Q(last_name__icontains=term))
    if level in RiskEvaluation.Level.values:
        socios = socios.filter(latest_level=level)
    plan = request.GET.get("plan", "")
    if plan in ("Smart", "Black"):
        socios = socios.filter(latest_plan=plan)
    socios = socios.order_by("-latest_probability", "last_name", "first_name")
    page = Paginator(socios, 30).get_page(request.GET.get("page"))
    return render(request, "retention/risk_list.html", {"socios": page, "page": page,
        "query": query, "level": level, "plan": plan, **pagination_context(request, page)})


@roles_required(StaffUser.Role.RETENTION, StaffUser.Role.ADMIN)
def action_list(request):
    actions = RetentionAction.objects.select_related("socio", "responsible", "evaluation")
    query = request.GET.get("q", "").strip()
    for term in query.split():
        actions = actions.filter(Q(socio__dni__icontains=term) | Q(socio__first_name__icontains=term) |
            Q(socio__last_name__icontains=term) | Q(responsible__email__icontains=term))
    action_type = request.GET.get("type", "")
    if action_type in RetentionAction.Type.values:
        actions = actions.filter(action_type=action_type)
    result = request.GET.get("result", "")
    if result in RetentionAction.Result.values:
        actions = actions.filter(result=result)
    date_from, date_to = request.GET.get("from", ""), request.GET.get("to", "")
    for value, lookup in ((date_from, "created_at__date__gte"), (date_to, "created_at__date__lte")):
        try:
            day = date.fromisoformat(value)
        except ValueError:
            continue
        actions = actions.filter(**{lookup: day})
    page = Paginator(actions.order_by("-pk"), 30).get_page(request.GET.get("page"))
    return render(request, "retention/action_list.html", {"actions": page, "page": page,
        "query": query, "action_type": action_type, "result": result,
        "date_from": date_from, "date_to": date_to, "type_options": RetentionAction.Type.choices,
        "result_options": RetentionAction.Result.choices, **pagination_context(request, page)})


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

