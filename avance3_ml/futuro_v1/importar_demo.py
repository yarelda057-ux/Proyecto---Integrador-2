"""Importa solo los 24 socios sintéticos reservados, sin modificar registros existentes."""
import gzip
import importlib.util
import json
import os
import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from apps.accounts.models import StaffUser
from apps.members.models import (Socio,Plan,Membership,Payment,GymAttendance,DailyAppUsage,
    Complaint,FitnessClass,Instructor,ClassSession,ClassReservation,PlanChange)
from apps.analytics.models import RelationshipDeparture
from apps.analytics.inference import execute,member_inputs,artifact
from apps.analytics.outcomes import calculate,verify

base=Path(settings.BASE_DIR).parent/'avance3_ml'/'futuro_v1'
marker=Path(settings.BASE_DIR)/'backups'/'importacion_futuro_v1.json'
if marker.exists():
    raise SystemExit('Esta muestra ya fue importada. No se duplican registros.')
with gzip.open(base/'historial.json.gz','rt',encoding='utf-8') as f: payload=json.load(f)
start=date.fromisoformat(payload['start']); end=date.fromisoformat(payload['end'])
today=end+timedelta(days=1)
assert end < timezone.localdate(), 'La muestra no debe contener hechos futuros.'
spec=importlib.util.spec_from_file_location('pipeline',base/'pipeline.py')
pipeline=importlib.util.module_from_spec(spec); spec.loader.exec_module(pipeline)
people=[p for p in payload['people'] if p['id']>=296]
assert len(people)==24
if Socio.objects.filter(dni__in=[str(97000000+p['id']) for p in people]).exists():
    raise RuntimeError('Los DNI de la muestra ya existen; no se sobrescriben.')
backup=marker.parent/('antes_historial_futuro_'+timezone.localtime().strftime('%Y%m%d_%H%M%S')+'.sqlite3')
assert settings.DATABASES['default']['ENGINE']=='django.db.backends.sqlite3'
with sqlite3.connect(settings.DATABASES['default']['NAME']) as source, sqlite3.connect(backup) as dest: source.backup(dest)
actor=StaffUser.objects.filter(is_superuser=True,is_active=True).first() or StaffUser.objects.filter(role='admin',is_active=True).first()
assert actor
def at(day,hour): return timezone.make_aware(datetime.combine(day,time(hour)))
audit={'simulated':True,'history_start':str(start),'history_end':str(end),'members':[],'runs':[], 'backup':str(backup)}
with transaction.atomic():
    instructor=Instructor.objects.create(dni='97999999',first_name='Instructor',last_name='Simulado temporal',email='instructor.temporal@example.invalid',is_active=True)
    klass=FitnessClass.objects.create(name='Funcional · simulación temporal',description='Muestra sintética de cuatro años para comprobar ML.',is_active=True)
    sessions={}
    for index,p in enumerate(people):
        name=['Ana','Luis','María','Diego','Sofía','Carlos','Lucía','Mateo'][index%8]
        socio=Socio.objects.create(dni=str(97000000+p['id']),first_name=name,
            last_name=f'Simulado {p["id"]}',email=f'simulado.{p["id"]}@example.invalid',
            phone='',date_of_birth=date.fromisoformat(p['dob']),gender=p['gender'],
            joined_on=start+timedelta(days=p['joined']),status='active',registered_by=actor)
        audit['members'].append({'id':socio.pk,'simulation_id':p['id'],'profile':p['profile']})
        previous=None; mapped=[]
        for m in p['memberships']:
            begin=start+timedelta(days=m['start']); finish=start+timedelta(days=m['end'])
            plan=Plan.objects.get(name=m['plan'])
            membership=Membership.objects.create(socio=socio,plan=plan,start_date=begin,end_date=finish,
                agreed_amount=m['amount'],status='active' if finish>=today else 'expired',registered_by=actor)
            Payment.objects.create(socio=socio,membership=membership,paid_on=begin,amount=m['amount'],status='paid',recorded_by=actor)
            if previous and previous.plan_id!=plan.pk:
                change=PlanChange.objects.create(socio=socio,previous_membership=previous,new_membership=membership,
                    authorized_by=actor,effective_on=begin,reason='Cambio al renovar; escenario simulado.')
                PlanChange.objects.filter(pk=change.pk).update(authorized_at=at(begin,7))
            mapped.append((m,membership)); previous=membership
        attendances=[]; app=[]; complaints=[]
        d=p['daily']
        for i in range(p['joined'],(end-start).days+1):
            day=start+timedelta(days=i)
            app.append(DailyAppUsage(socio=socio,day=day,usage_count=d['app'][i],recorded_by=actor))
            if d['visits'][i]:
                attendances.append(GymAttendance(socio=socio,checked_in_at=at(day,18 if d['reservations'][i] else 8),source='simulado-futuro-v1',recorded_by=actor))
            if d['complaints'][i]:
                complaints.append(Complaint(socio=socio,created_at=at(day,20),description='Simulado: observación sobre disponibilidad de equipos.',status='resolved',recorded_by=actor))
            if d['rejects'][i]:
                related=next(member for m,member in mapped if m['start']==i)
                for _ in range(d['rejects'][i]):
                    Payment.objects.create(socio=socio,membership=related,paid_on=day,amount=related.agreed_amount,
                        status='rejected',rejection_reason='Simulado: intento rechazado antes del pago confirmado.',recorded_by=actor)
            if d['departure'][i]:
                departure=RelationshipDeparture.objects.create(socio=socio,effective_on=day,
                    reason='Simulado: salida confirmada al terminar el período; una eventual reincorporación se registra por separado.',recorded_by=actor)
                RelationshipDeparture.objects.filter(pk=departure.pk).update(created_at=at(day,9))
            if d['reservations'][i]:
                if i not in sessions:
                    sessions[i]=ClassSession.objects.create(fitness_class=klass,instructor=instructor,starts_at=at(day,18),
                        ends_at=at(day,19),capacity=30,status='completed')
                reservation=ClassReservation.objects.create(socio=socio,session=sessions[i],status='attended' if d['visits'][i] else 'no_show',recorded_by=actor)
                ClassReservation.objects.filter(pk=reservation.pk).update(reserved_at=at(day,7))
        GymAttendance.objects.bulk_create(attendances,batch_size=500)
        DailyAppUsage.objects.bulk_create(app,batch_size=500)
        Complaint.objects.bulk_create(complaints,batch_size=500)
        # Validate exact agreement between training features and web aggregation at three dates.
        for offset in (90,7,0):
            cutoff=end-timedelta(days=offset)
            if (cutoff-socio.joined_on).days<30: continue
            expected=pipeline.features(p,(cutoff-start).days,start)
            raw,_=member_inputs(socio,cutoff-timedelta(days=29),cutoff,artifact('adherence')[2]['input_limits'])
            assert raw==expected,(p['id'],cutoff,raw,expected)
        print(f'Socio {index+1}/24 importado y variables verificadas.',flush=True)
    ids=[m['id'] for m in audit['members']]
    lookup={m['id']:next(p for p in people if p['id']==m['simulation_id']) for m in audit['members']}
    for offset in (90,7,0):
        as_of=today-timedelta(days=offset)
        for objective in ('adherence','permanence','churn'):
            run=execute(objective,actor,as_of=as_of,member_ids=ids)
            audit['runs'].append(run.pk)
            if offset==90:
                for prediction in run.predictions.select_related('run__model','socio','feature_snapshot'):
                    p=lookup[prediction.socio_id]
                    expected=pipeline.targets(p,(run.period_end-start).days)[objective]
                    actual,_=calculate(prediction)
                    expected_text=expected if objective=='adherence' else ('Cumple meta' if expected else 'No cumple meta') if objective=='permanence' else ('Abandona' if expected else 'No abandona')
                    assert actual==expected_text,(p['id'],objective,actual,expected_text)
                    verify(prediction,actor,records_complete=True,today=today)
            print(f'Ejecución {run.pk}: {objective}, corte {run.period_end}, {run.completed_count} socios.',flush=True)
    marker.write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
print('Muestra importada; registros anteriores conservados.')
