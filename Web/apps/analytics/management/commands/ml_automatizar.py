import json
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand,CommandError
from django.utils import timezone
from apps.analytics.automation import weekly_predictions,check_finished_periods,weekly_date

class Command(BaseCommand):
    help="Predicciones semanales o comprobación diaria de períodos completos. Hora de Perú."
    def add_arguments(self,parser):
        parser.add_argument("--mode",choices=["weekly","outcomes"],required=True)
        parser.add_argument("--dry-run",action="store_true",help="Mostrar planificación sin modificar datos.")
    def handle(self,*args,**options):
        if options["dry_run"]:
            self.stdout.write(json.dumps({"mode":options["mode"],"today":str(timezone.localdate()),
                "monday":str(weekly_date()),"dry_run":True}))
            return
        folder=Path(settings.BASE_DIR)/"runtime";folder.mkdir(exist_ok=True)
        try:
            report=weekly_predictions() if options["mode"]=="weekly" else check_finished_periods()
        except Exception as exc:
            report={"errors":[str(exc)]}
        report.update(mode=options["mode"],timestamp=timezone.now().isoformat())
        with (folder/"ml-automation.jsonl").open("a",encoding="utf-8") as stream:
            stream.write(json.dumps(report,ensure_ascii=False)+"\n")
        self.stdout.write(json.dumps(report,ensure_ascii=False))
        if report.get("errors"):
            raise CommandError("La tarea tiene pendientes o fallos. Consulta runtime/ml-automation.jsonl; se puede reintentar.")
