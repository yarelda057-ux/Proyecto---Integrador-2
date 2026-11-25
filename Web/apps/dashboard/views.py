from django.db.models import Count
from django.shortcuts import render
from django.utils import timezone
from apps.accounts.decorators import roles_required
from apps.accounts.models import StaffUser
from apps.analytics.models import RiskEvaluation
from apps.analytics.selectors import socios_with_latest_risk
from apps.members.models import Socio
from apps.retention.models import RetentionAction


@roles_required(StaffUser.Role.RECEPTION, StaffUser.Role.OPERATIONS, StaffUser.Role.RETENTION, StaffUser.Role.ADMIN)
def home(request):
    socios = socios_with_latest_risk(Socio.activos.all())
    evaluated = socios.exclude(latest_evaluation_id__isnull=True)
    risk_counts = {row["latest_level"]: row["total"] for row in evaluated.values("latest_level").annotate(total=Count("id"))}
    high_risk = evaluated.filter(latest_level=RiskEvaluation.Level.HIGH).order_by("-latest_probability")[:6]
    month_start = timezone.localdate().replace(day=1)
    recent_actions = RetentionAction.objects.select_related("socio", "responsible").filter(created_at__date__gte=month_start)[:5]
    context = {
        "active_count": Socio.activos.filter(status=Socio.Status.ACTIVE).count(),
        "evaluated_count": evaluated.count(),
        "high_count": risk_counts.get(RiskEvaluation.Level.HIGH, 0),
        "medium_count": risk_counts.get(RiskEvaluation.Level.MEDIUM, 0),
        "low_count": risk_counts.get(RiskEvaluation.Level.LOW, 0),
        "action_count": RetentionAction.objects.filter(created_at__date__gte=month_start).count(),
        "high_risk": high_risk,
        "recent_actions": recent_actions,
    }
    return render(request, "dashboard/home.html", context)
