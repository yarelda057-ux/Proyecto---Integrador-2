"""Carga etapas de una historia sintética fija sin exponer hechos futuros."""
import calendar
import hashlib
import json
import random
from datetime import date,datetime,time,timedelta
from decimal import Decimal
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand,CommandError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from apps.accounts.models import StaffUser
from apps.members.models import (Socio,Plan,Membership,Payment,GymAttendance,DailyAppUsage,
    Instructor,FitnessClass,ClassSession,ClassReservation,Complaint,PlanChange)
from apps.analytics.inference import execute,candidates
from apps.analytics.automation import check_finished_periods
from apps.analytics.models import RelationshipDeparture

FIRST=date(2026,7,1)
LAST=date(2026,11,24)
PREFIX='demo-gradual-550-2026'
def at(day,hour,minute=0): return timezone.make_aware(datetime.combine(day,time(hour,minute)))
def months(day,n):
    number=day.year*12+day.month-1+n
    year,month=divmod(number,12);month+=1
    return date(year,month,min(day.day,calendar.monthrange(year,month)[1]))
def people():
    first=['Lucía','Mateo','Camila','Diego','Valeria','Andrés','Mariana','Gabriel','Natalia','Renato']
    last=['Rojas','Paredes','Flores','Torres','Salazar','Cabrera','Vargas','Quispe','Castillo','Medina']
    result=[]
    for i in range(550):
        rng=random.Random(7612026+i*257)
        # Five new members per day from July 1 through October 18.
        join=FIRST+timedelta(days=i//5)
        # Three independent name indexes give every simulated member a distinct full name.
        surname_one=last[(i//10)%10]
        surname_two=last[((i//100)+(i//10)+1)%10]
        result.append(dict(i=i,dni=str(96002000+i),first=first[i%10],last=f'{surname_one} {surname_two} (Prueba)',
            join=str(join),gender='F' if i%2==0 else 'M',born=str(date(1965+rng.randint(0,40),rng.randint(1,12),rng.randint(1,28))),
            profile=i%6,weekdays=rng.sample(range(7),[5,4,2,4,3,3][i%6]),hour=[7,12,18][i%3],
            plan='Black' if i%3==0 else 'Smart'))
    return result
def departure_on(m):
    # Fifty early members with lower, declining or irregular habits leave after 70–98 days.
    if m['i'] >= 100 or m['profile'] not in (2,3,5):
        return None
    return date.fromisoformat(m['join']) + timedelta(days=70 + 7 * (m['i'] % 5))

def roll(i,day,kind):
    value=f'{PREFIX}|{i}|{day}|{kind}'.encode()
    return int(hashlib.sha256(value).hexdigest()[:12],16)/(16**12)
def occupied(m,day):
    # A small subset has a delayed monthly renewal, including 7- and 8-day gaps.
    join=date.fromisoformat(m['join'])
    current=join
    while current<=day:
        end=months(current,1)-timedelta(days=1)
        if current<=day<=end:return current,end
        delay=[0,0,0,0,7,8][m['profile']]
        current=end+timedelta(days=1+delay)
    return None

class Command(BaseCommand):
    help='Avanza la base académica desde julio, con predicción semanal y comprobación posterior.'
    def add_arguments(self,parser):
        parser.add_argument('--hasta',type=date.fromisoformat,required=True)
    def handle(self,*args,**options):
        path=Path(settings.DATABASES['default']['NAME']).resolve()
        expected=Path(settings.BASE_DIR)/'db_demostracion_gradual.sqlite3'
        if path!=expected.resolve():raise CommandError('Este comando solo funciona con SMARTFIT_SQLITE_PATH=db_demostracion_gradual.sqlite3.')
        target=options['hasta']
        if not FIRST<=target<=LAST:raise CommandError('El corte debe estar entre 01/07/2026 y 24/11/2026.')
        actor=StaffUser.objects.filter(is_superuser=True).first()
        if not actor:raise CommandError('Crea o copia una cuenta administradora antes de avanzar.')
        plan={x.name:x for x in Plan.objects.filter(name__in=['Smart','Black'])}
        if len(plan)!=2:raise CommandError('Faltan planes Smart/Black.')
        progress=DailyAppUsage.objects.filter(socio__dni__startswith='96002').aggregate(day=Max('day'))['day']
        day=(progress+timedelta(days=1)) if progress else FIRST
        fixture=people();summary=[]
        while day<=target:
            with transaction.atomic():
                Membership.objects.filter(status='active',end_date__lt=day).update(status='expired')
                current=[]
                for m in fixture:
                    join=date.fromisoformat(m['join'])
                    if join>day:continue
                    socio,created=Socio.objects.get_or_create(dni=m['dni'],defaults=dict(first_name=m['first'],last_name=m['last'],
                        date_of_birth=date.fromisoformat(m['born']),gender=m['gender'],joined_on=join,
                        email=f"demo.{m['i']:03d}@example.invalid",phone=f"9{10000000+m['i']:08d}",status='active',registered_by=actor))
                    departure=departure_on(m)
                    if departure and day>=departure:
                        if day==departure:
                            departure_record,_=RelationshipDeparture.objects.get_or_create(socio=socio,effective_on=day,
                                defaults=dict(reason='Baja definitiva simulada: asistencia reducida y decisión de no continuar.',recorded_by=actor))
                            RelationshipDeparture.objects.filter(pk=departure_record.pk).update(created_at=at(day,20))
                            Membership.objects.filter(socio=socio,status='active').update(status='cancelled')
                            socio.status='inactive'
                            socio.save(update_fields=['status'])
                        continue
                    current.append((m,socio))
                    cover=occupied(m,day)
                    if cover and cover[0]==day:
                        Membership.objects.filter(socio=socio,status='active').update(status='expired')
                        chosen=plan[m['plan']]
                        if m['profile']==3 and (day-join).days>=60:chosen=plan['Black']
                        member=Membership.objects.create(socio=socio,plan=chosen,start_date=day,end_date=cover[1],
                            agreed_amount=chosen.monthly_price,status='active',registered_by=actor)
                        Membership.objects.filter(pk=member.pk).update(created_at=at(day,6))
                        if m['profile']==5 and day!=join:
                            Payment.objects.create(socio=socio,membership=member,paid_on=day,amount=chosen.monthly_price,
                                status='rejected',rejection_reason='Simulado: primer intento no aprobado.',recorded_by=actor)
                        Payment.objects.create(socio=socio,membership=member,paid_on=day,amount=chosen.monthly_price,status='paid',recorded_by=actor)
                        old=Membership.objects.filter(socio=socio).exclude(pk=member.pk).order_by('-start_date').first()
                        if old and old.plan_id!=member.plan_id:
                            change=PlanChange.objects.create(socio=socio,previous_membership=old,new_membership=member,
                                authorized_by=actor,effective_on=day,reason='Cambio al renovar; escenario académico.')
                            PlanChange.objects.filter(pk=change.pk).update(authorized_at=at(day,6))
                slots=[]
                if day.weekday()!=6:
                    for idx,hour in enumerate((7,12,18)):
                        klass=FitnessClass.objects.get(name=['Cycling','Funcional','Yoga'][idx]+' · Julio')
                        trainer=Instructor.objects.get(dni=str(96008000+idx))
                        slots.append(ClassSession.objects.create(fitness_class=klass,instructor=trainer,
                            starts_at=at(day,hour),ends_at=at(day,hour,50),capacity=25,status='completed'))
                seats={s.pk:0 for s in slots};apps=[];entries=[]
                for m,socio in current:
                    cover=occupied(m,day);eligible=bool(cover)
                    p=m['profile'];elapsed=(day-date.fromisoformat(m['join'])).days
                    base=[.87,.68,.35,.75,.25,.52][p]
                    if p==3 and elapsed>45:base=.15
                    if p==4 and elapsed>45:base=.78
                    if day.weekday() not in m['weekdays']:base*=.05
                    visit=eligible and roll(m['i'],day,'visit')<base
                    if visit:
                        entries.append(GymAttendance(socio=socio,checked_in_at=at(day,m['hour'],12),
                            recorded_by=actor,source='molinete_simulado'))
                        if roll(m['i'],day,'reentry')<.03:
                            entries.append(GymAttendance(socio=socio,checked_in_at=at(day,m['hour'],35),
                                recorded_by=actor,source='molinete_simulado'))
                    use=int(roll(m['i'],day,'app')<(.65 if visit else .18))
                    apps.append(DailyAppUsage(socio=socio,day=day,usage_count=use,recorded_by=actor))
                    if slots and eligible and roll(m['i'],day,'reserve')<(.20 if visit else .035):
                        session=slots[m['i']%3]
                        if seats[session.pk]<session.capacity:
                            status='attended' if visit else 'no_show'
                            reservation=ClassReservation.objects.create(socio=socio,session=session,status=status,recorded_by=actor)
                            ClassReservation.objects.filter(pk=reservation.pk).update(reserved_at=at(day,6,5))
                            seats[session.pk]+=1
                    if eligible and roll(m['i'],day,'complaint')<.0025:
                        Complaint.objects.create(socio=socio,created_at=at(day,20),description='Simulado: consulta sobre aforo o equipos.',
                            status='resolved',recorded_by=actor)
                DailyAppUsage.objects.bulk_create(apps)
                GymAttendance.objects.bulk_create(entries)
            # The stage is committed before running inference. A retry cannot duplicate its source events.
            if day.weekday()==0:
                for objective in ('adherence','permanence','churn'):
                    try:execute(objective,actor,as_of=day)
                    except ValueError as exc:
                        if 'No hay socios con datos completos' not in str(exc):raise
            checked=check_finished_periods(today=day)
            if checked['errors']:raise CommandError('Comprobación pendiente: '+str(checked['errors'][:3]))
            if day.weekday()==0 or day==target:
                ready,excluded=candidates(as_of=day+timedelta(days=1))
                entry=dict(day=str(day),active=len(current),ready=len(ready),pending=len(excluded),checked=checked['created'])
                summary.append(entry)
                self.stdout.write(json.dumps(entry,ensure_ascii=False))
            day+=timedelta(days=1)
        if not summary:self.stdout.write('Sin nuevos días por cargar.')
