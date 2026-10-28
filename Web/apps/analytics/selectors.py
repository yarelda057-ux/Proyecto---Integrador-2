from django.db.models import OuterRef, Subquery
from .models import RiskEvaluation


def socios_with_latest_risk(queryset):
    latest = RiskEvaluation.objects.filter(socio=OuterRef("pk")).order_by("-evaluated_at", "-pk")
    return queryset.annotate(
        latest_evaluation_id=Subquery(latest.values("pk")[:1]),
        latest_probability=Subquery(latest.values("probability")[:1]),
        latest_level=Subquery(latest.values("level")[:1]),
        latest_factors=Subquery(latest.values("factors")[:1]),
        latest_evaluated_at=Subquery(latest.values("evaluated_at")[:1]),
    )
