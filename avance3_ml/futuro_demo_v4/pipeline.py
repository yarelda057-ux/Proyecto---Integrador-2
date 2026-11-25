"""Simulación temporal reproducible. No utiliza datos personales reales."""
import argparse
import calendar
import gzip
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

RULE = 'future-30-60-v1'
COLS = ['edad','antiguedad_dias','visitas_semana','variacion_visitas','dias_ultima_visita',
        'pagos_rechazados_3m','clases_reservadas_mes','uso_app_mes','reclamos_6m','genero_M','tipo_plan_Smart','dias_para_vencimiento']
ROOT = Path(__file__).resolve().parent

def months(day, count):
    number = day.year * 12 + day.month - 1 + count
    year, month = divmod(number, 12)
    month += 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))

def simulate(index, start, end):
    rng = np.random.default_rng(20261123 + index * 103)
    n = (end-start).days+1
    joined = 0 if index == 0 else int(rng.integers(0, n-180))
    if index == 319:
        joined = n-15
    dob = date(start.year-int(rng.integers(19,61)), int(rng.integers(1,13)), int(rng.integers(1,28)))
    profile = index % 5
    state = [.85,.5,.25,.7,.35][profile]
    routine = set(rng.choice(7, size=[5,3,2,4,3][profile], replace=False).tolist())
    data = {k:np.zeros(n,dtype=int) for k in ('visits','app','reservations','complaints','rejects','covered','plan','departure')}
    memberships = []
    next_start = joined
    plan = 'Black' if rng.random()<.35 else 'Smart'
    for i in range(joined,n):
        day = start+timedelta(days=i)
        if (i-joined)%30==0:
            state = float(np.clip(.75*state + .25*rng.uniform(.1,.95) + rng.normal(0,.12), .05,.97))
            # Several-month changes in routine; never derive a label directly from profile.
            if rng.random()<.12:
                state = float(rng.uniform(.1,.9))
        if i == next_start:
            if rng.random()<.12 and memberships:
                plan = 'Black' if plan=='Smart' else 'Smart'
            duration = int(rng.choice([1,2,3,5],p=[.65,.16,.14,.05]))
            finish = months(day,duration)-timedelta(days=1)
            stop = (finish-start).days
            memberships.append({'start':i,'end':stop,'plan':plan,'months':duration,
                                'amount':duration*(99 if plan=='Smart' else 139)})
            data['covered'][i:min(n,stop+1)]=1
            data['plan'][i:min(n,stop+1)]=int(plan=='Smart')
            # Payment failures are failed attempts, followed by a separate successful payment.
            if rng.random()<.08+.14*(1-state):
                data['rejects'][i]=int(rng.choice([1,2],p=[.85,.15]))
            next_start = stop+1
        # Make the renewal decision on the last paid day using current behaviour only.
        if i+1 == next_start and i>=joined:
            recent = data['visits'][max(joined,i-29):i+1].sum()
            lapse_probability = .04 + .30*(1-state) + (.10 if recent<4 else 0)
            if rng.random()<lapse_probability:
                delay = int(rng.choice([3,7,8,14,30,60,120],p=[.20,.18,.12,.15,.15,.12,.08]))
                next_start += delay
                if delay>=30 and rng.random()<.35 and i+1<n:
                    data['departure'][i+1]=1
        valid = bool(data['covered'][i])
        chance = state if day.weekday() in routine else .04*state
        # Vacations and holidays can reduce attendance without a cancellation.
        if day.month in (1,7) and day.day<9:
            chance *= .6
        if valid and rng.random()<chance:
            data['visits'][i]=1
        if valid and rng.random()<.20*state:
            data['reservations'][i]=1
            if rng.random()<.80:
                data['visits'][i]=1
        data['app'][i]=int(rng.poisson((.08+.65*state+.3*data['visits'][i]) if valid else .03))
        # Daily cap is a declared simulator assumption, not a change to recorded inputs.
        data['app'][i]=min(data['app'][i],3)
        if valid and rng.random()<.002+.008*(1-state):
            data['complaints'][i]=1
    assert not np.any(data['visits']>data['covered'])
    return dict(id=index, joined=joined, dob=dob.isoformat(), gender='M' if rng.random()<.5 else 'F',
                profile=['Constante','Moderado','Ocasional','Cambiante','Recuperación'][profile],
                memberships=memberships, daily={k:v.tolist() for k,v in data.items()})

def features(person, cutoff, start):
    d=person['daily']; joined=person['joined']; day=start+timedelta(days=cutoff)
    visits=sum(d['visits'][cutoff-29:cutoff+1]); old=sum(d['visits'][max(joined,cutoff-59):cutoff-29])
    last=next((i for i in range(cutoff,joined-1,-1) if d['visits'][i]),joined)
    membership=next(m for m in reversed(person['memberships']) if m['start']<=cutoff)
    dob=date.fromisoformat(person['dob'])
    age=day.year-dob.year-((day.month,day.day)<(dob.month,dob.day))
    return dict(edad=age,antiguedad_dias=cutoff-joined,visitas_semana=round(visits/4.3,1),
        variacion_visitas=max(-100,min(60,round((visits-old)/old*100) if old else (60 if visits else 0))),
        dias_ultima_visita=cutoff-last,pagos_rechazados_3m=sum(d['rejects'][max(0,cutoff-89):cutoff+1]),
        clases_reservadas_mes=sum(d['reservations'][cutoff-29:cutoff+1]),uso_app_mes=sum(d['app'][cutoff-29:cutoff+1]),
        reclamos_6m=sum(d['complaints'][max(0,cutoff-179):cutoff+1]),genero_M=int(person['gender']=='M'),
        tipo_plan_Smart=int(membership['plan']=='Smart'),dias_para_vencimiento=membership['end']-cutoff)

def targets(person, cutoff):
    d=person['daily']
    visits=sum(d['visits'][cutoff+1:cutoff+31])
    end=cutoff+30
    last=next((i for i in range(end,person['joined']-1,-1) if d['covered'][i]),None)
    churn=any(d['departure'][cutoff+1:end+1]) or (not d['covered'][end] and (last is None or end-last>7))
    gap=0
    for i in range(cutoff,person['joined']-1,-1):
        if d['covered'][i]: break
        gap+=1
    longest=0
    for i in range(cutoff+1,cutoff+61):
        gap=0 if d['covered'][i] else gap+1
        longest=max(longest,gap)
    permanence=bool(d['covered'][cutoff+60]) and longest<=7 and not any(d['departure'][cutoff+1:cutoff+61])
    return dict(adherence='Alta' if visits>=15 else 'Media' if visits>=7 else 'Baja',
                churn=int(churn),permanence=int(permanence))

def generate(end):
    start=date(end.year-4,end.month,end.day)+timedelta(days=1)
    n=(end-start).days+1
    people=[simulate(i,start,end) for i in range(320)]
    rows=[]
    for p in people:
        for c in range(59,n-60,30):
            if c-p['joined']<30: continue
            rows.append(dict(socio_simulado=p['id'],cutoff=(start+timedelta(days=c)).isoformat(),
                **features(p,c,start),**targets(p,c),cohort='demo' if p['id']>=296 else 'development'))
    payload=dict(seed=20261123,start=start.isoformat(),end=end.isoformat(),rule_version=RULE,people=people)
    with gzip.open(ROOT/'historial.json.gz','wt',encoding='utf-8') as f: json.dump(payload,f)
    with gzip.open(ROOT/'ventanas.json.gz','wt',encoding='utf-8') as f: json.dump(rows,f)
    print(f'Historial {start} a {end}: {len(people)} socios sintéticos, {len(rows)} ventanas.',flush=True)
    return payload,pd.DataFrame(rows)

def train(payload,frame):
    end=date.fromisoformat(payload['end'])
    # Purge 60 days of outcomes at every boundary; validation and test include only later cutoffs.
    val_start=end-timedelta(days=364)
    test_start=end-timedelta(days=184)
    dates=pd.to_datetime(frame.cutoff)
    dev=frame.cohort.eq('development')
    train_mask=dev & ((dates+pd.Timedelta(days=60))<pd.Timestamp(val_start))
    val_mask=dev & (dates>=pd.Timestamp(val_start)) & ((dates+pd.Timedelta(days=60))<pd.Timestamp(test_start))
    test_mask=dev & (dates>=pd.Timestamp(test_start))
    parts={name:frame.loc[mask] for name,mask in [('train',train_mask),('validation',val_mask),('test',test_mask)]}
    assert pd.to_datetime(parts['train'].cutoff).max()+pd.Timedelta(days=60)<pd.to_datetime(parts['validation'].cutoff).min()
    assert pd.to_datetime(parts['validation'].cutoff).max()+pd.Timedelta(days=60)<pd.to_datetime(parts['test'].cutoff).min()
    candidates={
        'adherence':[DecisionTreeClassifier(max_depth=d,min_samples_leaf=30,random_state=42) for d in (4,6,8)],
        'permanence':[make_pipeline(StandardScaler(),LogisticRegression(C=c,max_iter=2000,random_state=42)) for c in (.1,1,10)],
        'churn':[RandomForestClassifier(n_estimators=200,max_depth=d,min_samples_leaf=15,class_weight='balanced',random_state=42,n_jobs=2) for d in (6,10)],
    }
    report={'rule_version':RULE,'simulated':True,'history_start':payload['start'],'history_end':payload['end'],
        'split':{k:{'rows':len(v),'first_cutoff':v.cutoff.min(),'last_cutoff':v.cutoff.max(),'members':int(v.socio_simulado.nunique())} for k,v in parts.items()},
        'limitations':['Solo datos sintéticos; no mide precisión con clientes reales.',
            'Socios repetidos entre períodos para evaluar seguimiento temporal; 24 socios adicionales reservados para demostración.',
            'Los objetivos se calculan con datos futuros; esos datos no forman parte de las variables de entrada.',
            'Frecuencias y perfiles del generador son supuestos, no estadísticas verificadas de un gimnasio.',
            'Probabilidades sin calibración; no interpretar como porcentajes clínicos ni garantías.'], 'models':{}}
    models={}
    for objective,options in candidates.items():
        tr,va,te=[parts[k] for k in ('train','validation','test')]
        scores=[]
        for model in options:
            model.fit(tr[COLS],tr[objective])
            scores.append(float(f1_score(va[objective],model.predict(va[COLS]),average='macro',zero_division=0)))
        selected=options[int(np.argmax(scores))]
        # Selection ends here; never tune or refit after inspecting test scores.
        pred=selected.predict(te[COLS]); classes=selected.classes_.tolist()
        baseline=DummyClassifier(strategy='most_frequent').fit(tr[COLS],tr[objective]).predict(te[COLS])
        info=dict(validation_f1_macro=scores,selected_index=int(np.argmax(scores)),
            accuracy=float(accuracy_score(te[objective],pred)),f1_macro=float(f1_score(te[objective],pred,average='macro',zero_division=0)),
            baseline_accuracy=float(accuracy_score(te[objective],baseline)),baseline_f1_macro=float(f1_score(te[objective],baseline,average='macro',zero_division=0)),
            classes=classes,confusion_matrix=confusion_matrix(te[objective],pred,labels=classes).tolist(),
            classification_report=classification_report(te[objective],pred,output_dict=True,zero_division=0),
            train_accuracy=float(accuracy_score(tr[objective],selected.predict(tr[COLS]))))
        report['models'][objective]=info
        bundle={'modelo':selected,'columnas':COLS,'outcome_rule_version':RULE,'dataset_version':'longitudinal-demo-v4',
            'history_end':payload['end'],'metrics':dict(info,outcome_rule_version=RULE),
            'input_limits':{'antiguedad_dias':(end-date.fromisoformat(payload['start'])).days,
                'visitas_semana':7,'dias_ultima_visita':1461,'pagos_rechazados_3m':10,
                'clases_reservadas_mes':30,'uso_app_mes':90,'reclamos_6m':180}}
        filename=f'modelo_{objective}_futuro_demo_v4.pkl'
        joblib.dump(bundle,ROOT/filename)
        models[objective]={'file':filename,'sha256':hashlib.sha256((ROOT/filename).read_bytes()).hexdigest()}
        print(f'{objective}: test accuracy={info["accuracy"]:.3f}, F1 macro={info["f1_macro"]:.3f}, baseline F1={info["baseline_f1_macro"]:.3f}',flush=True)
    (ROOT/'evaluacion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'manifest.json').write_text(json.dumps(dict(rule_version=RULE,models=models),indent=2),encoding='utf-8')
    lines=['EVALUACIÓN TEMPORAL CON DATOS SIMULADOS',f'Historial: {payload["start"]} a {payload["end"]}',
        'Modelo | Exactitud | F1 macro | F1 base mayoritaria']
    for key,m in report['models'].items():
        lines.append(f'{key} | {m["accuracy"]:.3f} | {m["f1_macro"]:.3f} | {m["baseline_f1_macro"]:.3f}')
    lines.extend(['','Separación temporal:']+[f'{k}: {v}' for k,v in report['split'].items()])
    lines.extend(['','Limitaciones:']+report['limitations'])
    (ROOT/'RESULTADOS.txt').write_text('\n'.join(lines),encoding='utf-8')
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--end',type=date.fromisoformat,required=True)
    args=parser.parse_args()
    if (ROOT/'manifest.json').exists():
        raise SystemExit('Esta versión ya existe. Conserva sus resultados; usa otro directorio para un experimento nuevo.')
    payload,frame=generate(args.end)
    train(payload,frame)
