import json
import random
import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, connection
from django.utils import timezone
from apps.accounts.models import StaffUser
from apps.members.models import Socio, Plan, Membership, Payment, GymAttendance, Instructor, FitnessClass, ClassSession, ClassReservation, MonthlyAppUsage, Complaint
from apps.members.purchase_forms import add_months
from apps.analytics.inference import candidates, execute

class Command(BaseCommand):
    help = "Carga única de historial SIMULADO desde julio, con respaldo y manifiesto."
    def handle(self, *args, **options):
        today=timezone.localdate()
        start=date(today.year,7,1)
        if today<start: raise CommandError("La fecha actual debe ser posterior al 1 de julio.")
        if connection.vendor!="sqlite": raise CommandError("Este comando está preparado para la base SQLite de pruebas.")
        backup_dir=Path(settings.BASE_DIR)/"backups"
        backup_dir.mkdir(exist_ok=True)
        marker=backup_dir/f"historial_simulado_{today.year}_julio.json"
        if marker.exists(): raise CommandError("Esta carga ya se realizó. Revisa el manifiesto antes de repetirla.")
        backup=backup_dir/f"antes_historial_{timezone.now():%Y%m%d_%H%M%S}.sqlite3"
        connection.ensure_connection()
        with sqlite3.connect(backup) as destination:
            connection.connection.backup(destination)
        self.stdout.write(f"Respaldo: {backup}")
        actor=StaffUser.objects.filter(is_superuser=True,is_active=True).first()
        if not actor: raise CommandError("Se requiere un administrador activo.")
        manifest={"simulated":True,"from":str(start),"through":str(today),"backup":str(backup),"changes":[],"created":{}}
        def track(obj):
            manifest["created"].setdefault(obj._meta.label,[]).append(obj.pk)
            return obj
        def at(day,hour=12,minute=0):
            return timezone.make_aware(datetime.combine(day,time(hour,minute)))
        def stamp(obj,field,value):
            type(obj).objects.filter(pk=obj.pk).update(**{field:value})
        rng=random.Random(20260701)
        with transaction.atomic():
            socios=list(Socio.activos.filter(status="active").order_by("pk"))
            instructor=Instructor.objects.filter(is_active=True).first()
            if not instructor:
                instructor=track(Instructor.objects.create(dni="99000001",first_name="Instructor",last_name="Simulado",is_active=True))
            klass=track(FitnessClass.objects.create(name=f"Entrenamiento simulado julio {today.year}",description="Sesiones ficticias para pruebas del historial."))
            for index,socio in enumerate(socios):
                profile=index%4
                before={"id":socio.pk,"joined_on":str(socio.joined_on),"date_of_birth":str(socio.date_of_birth),"gender":socio.gender,"dni":socio.dni}
                socio.joined_on=min(socio.joined_on,start)
                if not socio.date_of_birth: socio.date_of_birth=date(today.year-25-index,2,10)
                if not socio.gender: socio.gender="F" if index%2 else "M"
                if not socio.dni:
                    candidate=90000000+socio.pk
                    while Socio.objects.filter(dni=str(candidate)).exists(): candidate+=100
                    socio.dni=str(candidate)
                socio.save()
                stamp(socio,"created_at",at(socio.joined_on,8))
                manifest["changes"].append({"socio":before,"profile":["constante","moderado","en_descenso","baja_asistencia"][profile]})
                # Close legacy unlimited memberships before the simulated history.
                old=Membership.objects.filter(socio=socio,start_date__lt=start)
                for member in old:
                    manifest["changes"].append({"membership":member.pk,"previous_end":str(member.end_date),"previous_status":member.status})
                    member.end_date=start-timedelta(days=1); member.status="expired"; member.save()
                existing=list(Membership.objects.filter(socio=socio,start_date__gte=start).order_by("start_date"))
                plan=existing[-1].plan if existing else Plan.objects.get(name="Smart" if index%2 else "Black")
                if not plan.monthly_price: raise CommandError(f"Falta precio del plan {plan.name}.")
                month=start
                while month<=today:
                    next_month=add_months(month,1)
                    last=min(next_month-timedelta(days=1),today)
                    # Fill gaps before preexisting memberships without altering their payments.
                    next_existing=next((m for m in existing if m.start_date>=month),None)
                    coverage=Membership.objects.filter(socio=socio,start_date__lte=month).exclude(status__in=["pending","cancelled"]).filter(end_date__gte=month).first()
                    if not coverage:
                        end=next_month-timedelta(days=1)
                        if next_existing and next_existing.start_date<=end:
                            end=next_existing.start_date-timedelta(days=1)
                        if end>=month:
                            status="expired" if end<today else "active"
                            coverage=track(Membership.objects.create(socio=socio,plan=plan,start_date=month,end_date=end,
                                agreed_amount=plan.monthly_price,status=status,registered_by=actor))
                            stamp(coverage,"created_at",at(month,8))
                            if profile>=2 and month.month in (8,9,10):
                                track(Payment.objects.create(socio=socio,membership=coverage,paid_on=month,amount=coverage.agreed_amount,
                                    status="rejected",rejection_reason="SIMULADO: intento rechazado; pago posterior confirmado.",recorded_by=actor))
                            track(Payment.objects.create(socio=socio,membership=coverage,paid_on=month,amount=coverage.agreed_amount,status="paid",recorded_by=actor))
                    completed=next_month<=today.replace(day=1)
                    counts=[[18,19,18,20,18],[10,9,10,9,10],[16,12,8,3,3],[5,4,2,1,2]][profile]
                    desired=counts[min(month.month-7,4)]
                    days=list(range(1,(next_month-month).days+1))
                    if profile>=2 and month.month>=10:
                        days=days[:10]
                    selected=sorted(rng.sample(days,min(desired,len(days))))
                    visit_days=[]
                    for day_number in selected:
                        day=month.replace(day=day_number)
                        if day>today or at(day,18)>timezone.now(): continue
                        if not GymAttendance.objects.filter(socio=socio,checked_in_at__date=day).exists():
                            track(GymAttendance.objects.create(socio=socio,checked_in_at=at(day,17,50),source="simulado_julio",recorded_by=actor))
                        visit_days.append(day)
                    app_count=[24,12,3,1][profile]
                    if not completed: app_count=round(app_count*last.day/(next_month-month).days)
                    app,created=MonthlyAppUsage.objects.get_or_create(socio=socio,period=month,defaults={"usage_count":app_count,"recorded_by":actor})
                    if created: track(app); stamp(app,"recorded_at",min(at(last,20),timezone.now()))
                    for day in visit_days[::4] if profile<2 else visit_days[:1]:
                        session,created=ClassSession.objects.get_or_create(fitness_class=klass,instructor=instructor,starts_at=at(day,18),
                            defaults={"ends_at":at(day,19),"capacity":20,"status":"completed" if at(day,19)<=timezone.now() else "scheduled"})
                        if created: track(session)
                        reservation=track(ClassReservation.objects.create(socio=socio,session=session,status="attended",recorded_by=actor))
                        stamp(reservation,"reserved_at",at(day,9))
                    if profile>=2 and month.month in (8,10):
                        complaint_day=month+timedelta(days=6)
                        if complaint_day<=today:
                            track(Complaint.objects.create(socio=socio,created_at=at(complaint_day,12),description="SIMULADO: inconformidad con disponibilidad de horarios.",
                                status="resolved" if month.month==8 else "open",recorded_by=actor))
                    month=next_month
            eligible,excluded=candidates()
            manifest["eligible_count"]=len(eligible)
            manifest["excluded"]=[{"id":item["socio"].pk,"reason":item["reason"]} for item in excluded]
            if len(eligible)!=len(socios):
                raise CommandError("La validación detectó socios no elegibles; se revierte la carga: "+str(manifest["excluded"]))
            # Verify consistency before committing the synthetic history.
            for socio in socios:
                periods=list(socio.memberships.exclude(status__in=["pending","cancelled"]).order_by("start_date"))
                for left,right in zip(periods,periods[1:]):
                    if left.end_date and left.end_date>=right.start_date:
                        raise CommandError(f"Superposición de membresías: socio {socio.pk}.")
            manifest["prediction_runs"]=[]
            for objective in ("adherence","permanence","churn"):
                run=execute(objective,actor)
                manifest["prediction_runs"].append({"id":run.pk,"objective":objective,"count":run.completed_count})
        marker.write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
        self.stdout.write(json.dumps({"eligible":manifest["eligible_count"],"created":{k:len(v) for k,v in manifest["created"].items()},"runs":manifest["prediction_runs"],"manifest":str(marker)},ensure_ascii=False))
