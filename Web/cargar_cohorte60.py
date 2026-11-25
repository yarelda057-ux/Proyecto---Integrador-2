"""Muestra sintética independiente para primera predicción; no ejecuta ML."""
import os, random, json, sqlite3, calendar
from pathlib import Path
from datetime import date, datetime, time, timedelta
from decimal import Decimal
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from apps.members.models import (Socio,Plan,Membership,Payment,GymAttendance,DailyAppUsage,
    Complaint,Instructor,FitnessClass,ClassSession,ClassReservation,PlanChange)
from apps.accounts.models import StaffUser
from apps.analytics.models import Prediction,PredictionRun
from apps.analytics.inference import candidates

today=timezone.localdate(); end=today-timedelta(days=1)
folder=Path(settings.BASE_DIR)/'backups';folder.mkdir(exist_ok=True)
marker=folder/'cohorte60_primera_prediccion.json'
if marker.exists(): raise RuntimeError('La muestra ya existe; no se duplica.')
if Socio.objects.filter(dni__in=[str(96001000+i) for i in range(60)]).exists(): raise RuntimeError('DNI de muestra ya utilizados.')
assert settings.DATABASES['default']['ENGINE']=='django.db.backends.sqlite3'
backup=folder/('antes_cohorte60_'+timezone.localtime().strftime('%Y%m%d_%H%M%S')+'.sqlite3')
with sqlite3.connect(settings.DATABASES['default']['NAME']) as source,sqlite3.connect(backup) as dest: source.backup(dest)
actor=StaffUser.objects.filter(is_superuser=True,is_active=True).first() or StaffUser.objects.filter(role='admin',is_active=True).first()
assert actor
plans={p.name:p for p in Plan.objects.filter(name__in=['Smart','Black'])}
assert len(plans)==2 and all(p.monthly_price and p.monthly_price>0 for p in plans.values())
def at(day,hour,minute=0): return timezone.make_aware(datetime.combine(day,time(hour,minute)))
def months(day,n):
    y,m=divmod(day.year*12+day.month-1+n,12);m+=1
    return date(y,m,min(day.day,calendar.monthrange(y,m)[1]))
names_f=['Valeria','Camila','Daniela','Andrea','Gabriela','Paola','Natalia','Fernanda','Renata','Carolina']
names_m=['Joaquín','Sebastián','Adrián','Gabriel','Rodrigo','Martín','Alonso','Nicolás','Eduardo','Andrés']
surnames=['Salazar','Mendoza','Quispe','Paredes','Castillo','Vega','Cárdenas','Flores','Ramos','Cabrera','Torres','Aguilar']
counts={};ids=[]
def track(obj):
    counts[obj._meta.label]=counts.get(obj._meta.label,0)+1
    return obj
before_predictions=Prediction.objects.count();before_runs=PredictionRun.objects.count()
audit={'simulated':True,'seed':20261124,'complete_through':str(end),'backup':str(backup),'members':[]}
with transaction.atomic():
    audit['previous_statuses']=list(Socio.objects.values('pk','status'))
    Socio.objects.filter(status='active').update(status='inactive')
    instructors=[]
    for i,(first,last) in enumerate([('Patricia','Medina'),('Ricardo','Soto'),('Elena','Vargas'),('Fernando','Campos')]):
        instructors.append(track(Instructor.objects.create(dni=str(96009000+i),first_name=first,last_name=last+' (Prueba 60)',email=f'instructor60.{i}@example.invalid',phone=f'90009000{i}',is_active=True)))
    classes=[]
    for name in ['Cycling','Funcional','Yoga','Baile fitness']:
        classes.append(track(FitnessClass.objects.create(name=name+' · Prueba 60',description='Actividad de muestra sintética, sin participantes reales.',is_active=True)))
    # Three sessions daily in different time slots; no instructor overlap.
    sessions={};start=end-timedelta(days=89)
    for offset in range(97):
        day=start+timedelta(days=offset)
        for slot,hour in enumerate([7,12,19]):
            kind=(day.weekday()+slot)%4
            status='completed' if day<today else 'scheduled'
            session=track(ClassSession.objects.create(fitness_class=classes[kind],instructor=instructors[kind],
                starts_at=at(day,hour),ends_at=at(day,hour,50),capacity=25,status=status))
            sessions[(day,slot)]=session
    occupancy={}
    for i in range(60):
        rng=random.Random(20261124+i*997)
        gender='F' if i%2==0 else 'M'
        first=(names_f if gender=='F' else names_m)[(i//2)%10]
        last=surnames[i%12]+' '+surnames[(i//12+5)%12]+' (Prueba 60)'
        joined=end-timedelta(days=rng.randint(60,89))
        birth=date(today.year-rng.randint(19,62),rng.randint(1,12),rng.randint(1,28))
        socio=track(Socio.objects.create(dni=str(96001000+i),first_name=first,last_name=last,gender=gender,date_of_birth=birth,
            joined_on=joined,email=f'socio60.{i+1:02d}@example.invalid',phone=f'9000100{i:02d}',registered_by=actor,status='active'))
        ids.append(socio.pk)
        profile=i%6; routine=set(rng.sample(range(7),[5,3,2,5,4,3][profile]));slot=i%3
        plan=plans['Black' if i%3==0 else 'Smart'];begin=joined;previous=None;paid=[]
        while begin<=end:
            duration=3 if i%7==0 else 1
            finish=months(begin,duration)-timedelta(days=1)
            if previous and i%10==0 and plan.name=='Smart': plan=plans['Black']
            member=track(Membership.objects.create(socio=socio,plan=plan,start_date=begin,end_date=finish,
                agreed_amount=plan.monthly_price*duration,status='active' if finish>=today else 'expired',registered_by=actor))
            Membership.objects.filter(pk=member.pk).update(created_at=at(begin,6))
            if i%9==0 and previous:
                track(Payment.objects.create(socio=socio,membership=member,paid_on=begin,amount=member.agreed_amount,
                    status='rejected',rejection_reason='Simulado: intento rechazado antes de confirmar el pago.',recorded_by=actor))
            track(Payment.objects.create(socio=socio,membership=member,paid_on=begin,amount=member.agreed_amount,status='paid',recorded_by=actor))
            if previous and previous.plan_id!=plan.pk:
                change=track(PlanChange.objects.create(socio=socio,previous_membership=previous,new_membership=member,
                    effective_on=begin,authorized_by=actor,reason='Cambio de plan al renovar; muestra de prueba.'))
                PlanChange.objects.filter(pk=change.pk).update(authorized_at=at(begin,6))
            paid.append(member);previous=member
            # Some renewals occur after several uncovered days; no entries are generated in gaps.
            delay=rng.choice([0,2,5,8]) if profile==5 else 0
            begin=finish+timedelta(days=1+delay)
        attendance=[];apps=[];complaints=[]
        for offset in range((end-joined).days+1):
            day=joined+timedelta(days=offset)
            covered=any(m.start_date<=day<=m.end_date for m in paid)
            recent=day>end-timedelta(days=30)
            chance=[.91,.78,.55,.90 if not recent else .22,.30 if not recent else .88,.70][profile]
            if day.weekday() not in routine: chance*=.05
            # Short vacation near the middle of the history, without canceling membership.
            if i%8==0 and 32<=offset<=38: chance*=.05
            visit=covered and rng.random()<chance
            session=sessions[(day,slot)]
            reserve=covered and rng.random()<(.30 if visit else .04) and occupancy.get(session.pk,0)<session.capacity
            if reserve:
                cancelled=rng.random()<.12
                status='cancelled' if cancelled else 'attended' if visit else 'no_show'
                res=track(ClassReservation.objects.create(socio=socio,session=session,status=status,recorded_by=actor))
                ClassReservation.objects.filter(pk=res.pk).update(reserved_at=at(day,6,10))
                if not cancelled: occupancy[session.pk]=occupancy.get(session.pk,0)+1
            if visit:
                hour=[7,12,19][slot]
                attendance.append(GymAttendance(socio=socio,checked_in_at=at(day,hour-1,50),source='molinete_simulado',recorded_by=actor))
                if rng.random()<.025:
                    attendance.append(GymAttendance(socio=socio,checked_in_at=at(day,hour+1,5),source='molinete_simulado',recorded_by=actor))
            usage=int(rng.random()<(.6 if visit else .13))+int(reserve)
            apps.append(DailyAppUsage(socio=socio,day=day,usage_count=usage,recorded_by=actor))
            if covered and rng.random()<(.012 if profile==3 else .003):
                complaints.append(Complaint(socio=socio,created_at=at(day,20),description=rng.choice([
                    'Simulado: equipo fuera de servicio.','Simulado: espera por aforo de clase.','Simulado: consulta sobre cobro.']),
                    status='open' if (end-day).days<5 else 'resolved',recorded_by=actor))
        GymAttendance.objects.bulk_create(attendance);DailyAppUsage.objects.bulk_create(apps);Complaint.objects.bulk_create(complaints)
        for model,items in [(GymAttendance,attendance),(DailyAppUsage,apps),(Complaint,complaints)]:counts[model._meta.label]=counts.get(model._meta.label,0)+len(items)
        # Upcoming reservations are plans, never future attendance or app activity.
        if i%3==0:
            day=today+timedelta(days=1)
            if any(m.start_date<=day<=m.end_date for m in paid):
                session=sessions[(day,slot)]
                res=track(ClassReservation.objects.create(socio=socio,session=session,status='reserved',recorded_by=actor))
                ClassReservation.objects.filter(pk=res.pk).update(reserved_at=at(end,21))
        audit['members'].append({'id':socio.pk,'dni':socio.dni,'joined_on':str(joined),'profile':['constante','moderado','ocasional','reducción','recuperación','renovación tardía'][profile]})
        if (i+1)%10==0:print(f'{i+1}/60 socios preparados',flush=True)
    for objective in ('adherence','permanence','churn'):
        ready,missing=candidates(as_of=today,objective=objective)
        assert len(ready)==60 and not missing,(objective,len(ready),missing)
    assert not Prediction.objects.filter(socio_id__in=ids).exists()
    assert Prediction.objects.count()==before_predictions and PredictionRun.objects.count()==before_runs
    assert Socio.activos.filter(status='active').count()==60
    # Validate reservations/entries against coverage and session capacity using the generated cohort.
    for res in ClassReservation.objects.filter(socio_id__in=ids).select_related('session'):
        day=timezone.localdate(res.session.starts_at)
        assert Membership.objects.filter(socio_id=res.socio_id,start_date__lte=day,end_date__gte=day).exists()
        if res.status=='attended':assert GymAttendance.objects.filter(socio_id=res.socio_id,checked_in_at__date=day).exists()
    audit['created_counts']=counts
marker.write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'active':60,'eligible':60,'new_predictions':0,'complete_through':str(end),'counts':counts},ensure_ascii=False),flush=True)
