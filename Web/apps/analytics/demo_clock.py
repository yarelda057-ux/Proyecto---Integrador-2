from datetime import timedelta
from pathlib import Path
from django.conf import settings
from django.db.models import Max
from django.utils import timezone


def last_loaded_date():
    if Path(settings.DATABASES["default"]["NAME"]).name != "db_demostracion_gradual.sqlite3":
        return None
    from apps.members.models import DailyAppUsage
    return DailyAppUsage.objects.filter(socio__dni__startswith="96002").aggregate(day=Max("day"))["day"]


def today():
    last = last_loaded_date()
    return last + timedelta(days=1) if last else timezone.localdate()


def stage_date(request):
    return {"demo_last_loaded": last_loaded_date()}
