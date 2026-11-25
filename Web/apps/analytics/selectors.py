from django.db.models import OuterRef, Subquery, Value, JSONField
from .models import Prediction

def socios_with_latest_risk(queryset):
    latest=Prediction.objects.filter(socio=OuterRef("pk"),run__objective="churn",run__status="completed",run__is_archived=False).order_by("-feature_snapshot__cutoff_date","-created_at","-pk")
    return queryset.annotate(
        latest_evaluation_id=Subquery(latest.values("pk")[:1]),
        latest_probability=Subquery(latest.values("score")[:1]),
        latest_level=Subquery(latest.values("risk_level")[:1]),
        latest_factors=Value([],output_field=JSONField()),
        latest_plan=Subquery(latest.values("feature_snapshot__plan_type")[:1]),
        latest_evaluated_at=Subquery(latest.values("created_at")[:1]),
    )

