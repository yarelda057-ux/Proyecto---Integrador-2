from datetime import timedelta
from django.db.models import Q
from django.utils import timezone
from .inference import execute
from .job_lock import job_lock
from .models import Prediction
from .outcomes import verify

def weekly_date(today=None):
    today=today or timezone.localdate()
    return today-timedelta(days=today.weekday())

def weekly_predictions(today=None):
    monday=weekly_date(today)
    results={}; errors={}
    for objective in ("adherence","permanence","churn"):
        try:
            run=execute(objective,None,as_of=monday)
            results[objective]={"run":run.pk,"cutoff":str(run.period_end),"members":run.completed_count}
        except Exception as exc:
            errors[objective]=str(exc)
    return {"monday":str(monday),"results":results,"errors":errors}

def check_finished_periods(today=None):
    today=today or timezone.localdate()
    count=0; errors=[]
    with job_lock("observed-outcomes"):
        due=Prediction.objects.filter(run__status="completed",run__is_archived=False,
            observed_outcome__isnull=True).filter(
            Q(run__objective__in=["adherence","churn"],feature_snapshot__cutoff_date__lt=today-timedelta(days=30)) |
            Q(run__objective="permanence",feature_snapshot__cutoff_date__lt=today-timedelta(days=60))
        ).select_related("run__model","feature_snapshot","socio").order_by("pk")
        for prediction in due.iterator(chunk_size=100):
            try:
                _,created=verify(prediction,None,records_complete=True,today=today)
                count+=int(created)
            except Exception as exc:
                errors.append({"prediction":prediction.pk,"reason":str(exc)})
    return {"checked_on":str(today),"created":count,"errors":errors}
