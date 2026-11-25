import argparse
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

FEATURE_COLUMNS = [
    "edad",
    "antiguedad_dias",
    "visitas_semana",
    "variacion_visitas",
    "dias_ultima_visita",
    "pagos_rechazados_3m",
    "clases_reservadas_mes",
    "uso_app_mes",
    "reclamos_6m",
    "genero_M",
    "tipo_plan_Smart",
]

PROFILES = {
    "atleta_constante": {
        "weight": 0.16,
        "visit_prob": 0.62,
        "class_affinity": 0.45,
        "no_show_prob": 0.08,
        "app_lambda": 1.35,
        "pay_fail_prob": 0.03,
        "pay_resolve_prob": 0.92,
        "renew_style": "puntual",
        "plan_smart_prob": 0.45,
        "complaint_prob": 0.008,
        "base_churn_monthly": 0.012,
        "drift_type": "estable",
    },
    "constante_moderado": {
        "weight": 0.22,
        "visit_prob": 0.36,
        "class_affinity": 0.30,
        "no_show_prob": 0.14,
        "app_lambda": 0.85,
        "pay_fail_prob": 0.06,
        "pay_resolve_prob": 0.85,
        "renew_style": "puntual",
        "plan_smart_prob": 0.68,
        "complaint_prob": 0.015,
        "base_churn_monthly": 0.025,
        "drift_type": "estable",
    },
    "entusiasta_en_declive": {
        "weight": 0.15,
        "visit_prob": 0.48,
        "class_affinity": 0.35,
        "no_show_prob": 0.18,
        "app_lambda": 0.95,
        "pay_fail_prob": 0.11,
        "pay_resolve_prob": 0.72,
        "renew_style": "retraso_corto",
        "plan_smart_prob": 0.75,
        "complaint_prob": 0.032,
        "base_churn_monthly": 0.075,
        "drift_type": "declive",
    },
    "recuperacion_progresiva": {
        "weight": 0.09,
        "visit_prob": 0.18,
        "class_affinity": 0.28,
        "no_show_prob": 0.15,
        "app_lambda": 0.70,
        "pay_fail_prob": 0.07,
        "pay_resolve_prob": 0.82,
        "renew_style": "puntual",
        "plan_smart_prob": 0.65,
        "complaint_prob": 0.018,
        "base_churn_monthly": 0.030,
        "drift_type": "mejora",
    },
    "ocasional_irregular": {
        "weight": 0.15,
        "visit_prob": 0.17,
        "class_affinity": 0.20,
        "no_show_prob": 0.28,
        "app_lambda": 0.35,
        "pay_fail_prob": 0.14,
        "pay_resolve_prob": 0.65,
        "renew_style": "retraso_largo",
        "plan_smart_prob": 0.80,
        "complaint_prob": 0.028,
        "base_churn_monthly": 0.065,
        "drift_type": "intermitente",
    },
    "reservador_clases": {
        "weight": 0.09,
        "visit_prob": 0.34,
        "class_affinity": 0.78,
        "no_show_prob": 0.22,
        "app_lambda": 1.25,
        "pay_fail_prob": 0.05,
        "pay_resolve_prob": 0.88,
        "renew_style": "puntual",
        "plan_smart_prob": 0.52,
        "complaint_prob": 0.022,
        "base_churn_monthly": 0.028,
        "drift_type": "estable",
    },
    "pagador_fantasma": {
        "weight": 0.08,
        "visit_prob": 0.03,
        "class_affinity": 0.04,
        "no_show_prob": 0.40,
        "app_lambda": 0.08,
        "pay_fail_prob": 0.16,
        "pay_resolve_prob": 0.60,
        "renew_style": "retraso_largo",
        "plan_smart_prob": 0.84,
        "complaint_prob": 0.020,
        "base_churn_monthly": 0.085,
        "drift_type": "estable",
    },
    "nunca_asiste": {
        "weight": 0.06,
        "visit_prob": 0.0,
        "class_affinity": 0.0,
        "no_show_prob": 0.0,
        "app_lambda": 0.03,
        "pay_fail_prob": 0.22,
        "pay_resolve_prob": 0.45,
        "renew_style": "retraso_largo",
        "plan_smart_prob": 0.88,
        "complaint_prob": 0.025,
        "base_churn_monthly": 0.140,
        "drift_type": "estable",
    },
}

PLAN_PRICES = {
    ("Smart", 1): 89.90,
    ("Smart", 2): 169.90,
    ("Smart", 3): 239.90,
    ("Smart", 6): 449.90,
    ("Black", 1): 129.90,
    ("Black", 2): 245.90,
    ("Black", 3): 349.90,
    ("Black", 6): 659.90,
}

DURATION_CHOICES = [1, 2, 3, 6]
DURATION_WEIGHTS = [0.58, 0.14, 0.20, 0.08]


@dataclass
class MembershipInterval:
    membresia_id: str
    socio_id: str
    plan: str
    meses: int
    fecha_inicio: date
    fecha_fin: date
    estado: str


def daterange(start_date: date, end_date: date):
    days = (end_date - start_date).days
    for offset in range(days + 1):
        yield start_date + timedelta(days=offset)


def generate_class_schedule(start_date: date, end_date: date, rng: np.random.Generator) -> pd.DataFrame:
    class_catalog = [
        ("Spinning", 24, [0, 2, 4, 5]),
        ("Funcional", 22, [0, 1, 3, 4]),
        ("Yoga", 18, [1, 3, 5]),
        ("Zumba", 26, [0, 2, 4]),
        ("CrossTraining", 20, [1, 2, 4, 5]),
    ]
    rows = []
    seq = 1
    for current_day in daterange(start_date, end_date):
        wd = current_day.weekday()
        for nombre, aforo, dias_semana in class_catalog:
            if wd in dias_semana:
                hora = "07:00" if wd in (1, 3, 5) else "19:00"
                rows.append(
                    {
                        "sesion_id": f"SES-{seq:06d}",
                        "fecha": current_day.isoformat(),
                        "disciplina": nombre,
                        "hora": hora,
                        "aforo_maximo": aforo,
                        "cupos_ocupados": 0,
                    }
                )
                seq += 1
    return pd.DataFrame(rows)


def choose_duration_months(rng: np.random.Generator) -> int:
    return int(rng.choice(DURATION_CHOICES, p=DURATION_WEIGHTS))


def add_months_days(start_d: date, months: int) -> date:
    return start_d + timedelta(days=30 * months - 1)


def is_covered_on_day(intervals: List[MembershipInterval], d: date) -> Optional[MembershipInterval]:
    for iv in intervals:
        if iv.estado == "pagada" and iv.fecha_inicio <= d <= iv.fecha_fin:
            return iv
    return None


def simulate_gym_history(
    n_socios: int,
    start_date: date,
    end_date: date,
    seed: int,
) -> Dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    profile_names = list(PROFILES.keys())
    profile_weights = np.array([PROFILES[k]["weight"] for k in profile_names], dtype=float)
    profile_weights /= profile_weights.sum()

    sesiones_df = generate_class_schedule(start_date, end_date, rng)
    sesiones_by_date: Dict[str, List[int]] = {}
    for idx, row in sesiones_df.iterrows():
        sesiones_by_date.setdefault(row["fecha"], []).append(idx)

    total_sim_days = (end_date - start_date).days
    max_enroll_offset = max(95, total_sim_days - 105)

    socios_rows = []
    membresias_rows = []
    pagos_rows = []
    ingresos_rows = []
    reservas_rows = []
    uso_app_rows = []
    reclamos_rows = []
    bajas_rows = []

    mem_seq = 1
    pay_seq = 1
    ing_seq = 1
    res_seq = 1
    rec_seq = 1
    baja_seq = 1

    for i in range(1, n_socios + 1):
        socio_id = f"GYM2-{i:05d}"
        prof_name = str(rng.choice(profile_names, p=profile_weights))
        prof = PROFILES[prof_name]

        genero = str(rng.choice(["M", "F"], p=[0.52, 0.48]))
        edad_base = int(np.clip(np.round(rng.normal(31, 10.5)), 14, 75))

        # Distribuir inscripciones a lo largo de la línea temporal dejando ventana suficiente
        if i <= int(n_socios * 0.25):
            enroll_offset = int(rng.integers(0, min(90, max_enroll_offset)))
        else:
            enroll_offset = int(rng.integers(0, max_enroll_offset))
        fecha_inscripcion = start_date + timedelta(days=enroll_offset)
        fecha_nacimiento = fecha_inscripcion - timedelta(days=int(edad_base * 365.25 + rng.integers(0, 360)))

        socios_rows.append(
            {
                "socio_simulado_id": socio_id,
                "nombre_ficticio": f"Socio_{i:05d}",
                "genero": genero,
                "fecha_nacimiento": fecha_nacimiento.isoformat(),
                "fecha_inscripcion": fecha_inscripcion.isoformat(),
                "perfil_latente_auditoria": prof_name,
            }
        )

        # Variabilidad individual dentro del perfil
        ind_visit = float(np.clip(prof["visit_prob"] * rng.uniform(0.72, 1.28), 0.0, 0.90))
        if prof_name == "nunca_asiste":
            ind_visit = 0.0
        ind_class = float(np.clip(prof["class_affinity"] * rng.uniform(0.75, 1.25), 0.0, 0.95))
        ind_app = float(np.clip(prof["app_lambda"] * rng.uniform(0.65, 1.40), 0.0, 3.5))
        ind_churn = float(np.clip(prof["base_churn_monthly"] * rng.uniform(0.70, 1.45), 0.005, 0.35))

        current_plan = "Smart" if rng.random() < prof["plan_smart_prob"] else "Black"
        paid_intervals: List[MembershipInterval] = []
        fecha_baja: Optional[date] = None

        # Compra inicial en la fecha de inscripción (si falla primer pago, reintenta en 1-2 días)
        cursor_purchase = fecha_inscripcion
        first_months = choose_duration_months(rng)
        if rng.random() < prof["pay_fail_prob"] * 0.6:
            m_id = f"MEM-{mem_seq:06d}"
            mem_seq += 1
            membresias_rows.append(
                {
                    "membresia_id": m_id,
                    "socio_simulado_id": socio_id,
                    "plan": current_plan,
                    "duracion_meses": first_months,
                    "fecha_registro": cursor_purchase.isoformat(),
                    "fecha_inicio": cursor_purchase.isoformat(),
                    "fecha_fin": add_months_days(cursor_purchase, first_months).isoformat(),
                    "estado": "cancelada_por_fallo_pago",
                }
            )
            pagos_rows.append(
                {
                    "pago_id": f"PAG-{pay_seq:06d}",
                    "membresia_id": m_id,
                    "socio_simulado_id": socio_id,
                    "fecha_pago": cursor_purchase.isoformat(),
                    "monto": PLAN_PRICES[(current_plan, first_months)],
                    "estado_pago": "rechazado",
                }
            )
            pay_seq += 1
            cursor_purchase = cursor_purchase + timedelta(days=int(rng.integers(1, 3)))

        if cursor_purchase <= end_date:
            m_id = f"MEM-{mem_seq:06d}"
            mem_seq += 1
            f_fin = add_months_days(cursor_purchase, first_months)
            iv = MembershipInterval(
                membresia_id=m_id,
                socio_id=socio_id,
                plan=current_plan,
                meses=first_months,
                fecha_inicio=cursor_purchase,
                fecha_fin=f_fin,
                estado="pagada",
            )
            paid_intervals.append(iv)
            membresias_rows.append(
                {
                    "membresia_id": m_id,
                    "socio_simulado_id": socio_id,
                    "plan": current_plan,
                    "duracion_meses": first_months,
                    "fecha_registro": cursor_purchase.isoformat(),
                    "fecha_inicio": cursor_purchase.isoformat(),
                    "fecha_fin": f_fin.isoformat(),
                    "estado": "pagada",
                }
            )
            pagos_rows.append(
                {
                    "pago_id": f"PAG-{pay_seq:06d}",
                    "membresia_id": m_id,
                    "socio_simulado_id": socio_id,
                    "fecha_pago": cursor_purchase.isoformat(),
                    "monto": PLAN_PRICES[(current_plan, first_months)],
                    "estado_pago": "aprobado",
                }
            )
            pay_seq += 1

        # Simular cadena de renovaciones y posible baja definitiva hasta end_date
        while paid_intervals and paid_intervals[-1].fecha_fin < end_date and fecha_baja is None:
            last_iv = paid_intervals[-1]
            # Evaluar probabilidad de baja definitiva antes o al vencer la membresía
            months_covered = max(1, last_iv.meses)
            p_baja_ciclo = 1.0 - (1.0 - ind_churn) ** months_covered
            if rng.random() < p_baja_ciclo:
                # Baja explícita puede ocurrir cerca del vencimiento o tras unos días sin renovar
                baja_offset = int(rng.integers(-3, 18))
                cand_baja = last_iv.fecha_fin + timedelta(days=baja_offset)
                cand_baja = max(last_iv.fecha_inicio + timedelta(days=5), cand_baja)
                if cand_baja <= end_date:
                    fecha_baja = cand_baja
                    motivo = str(
                        rng.choice(
                            ["costo", "mudanza", "falta_tiempo", "insatisfaccion", "motivo_personal"],
                            p=[0.30, 0.20, 0.28, 0.12, 0.10],
                        )
                    )
                    bajas_rows.append(
                        {
                            "baja_id": f"BAJ-{baja_seq:05d}",
                            "socio_simulado_id": socio_id,
                            "fecha_baja": fecha_baja.isoformat(),
                            "motivo": motivo,
                        }
                    )
                    baja_seq += 1
                    break

            # Determinar fecha de intento de renovación según estilo del socio
            style = prof["renew_style"]
            r_u = rng.random()
            if style == "puntual":
                if r_u < 0.78:
                    gap_days = 0
                elif r_u < 0.94:
                    gap_days = int(rng.integers(1, 8))
                else:
                    gap_days = int(rng.integers(8, 22))
            elif style == "retraso_corto":
                if r_u < 0.42:
                    gap_days = 0
                elif r_u < 0.80:
                    gap_days = int(rng.integers(1, 8))
                else:
                    gap_days = int(rng.integers(8, 26))
            else:
                if r_u < 0.25:
                    gap_days = 0
                elif r_u < 0.55:
                    gap_days = int(rng.integers(1, 8))
                else:
                    gap_days = int(rng.integers(8, 35))

            renew_attempt_date = last_iv.fecha_fin + timedelta(days=1 + gap_days)
            if renew_attempt_date > end_date:
                break

            # Cambio eventual entre Smart y Black (upgrade/downgrade)
            if rng.random() < 0.16:
                current_plan = "Black" if current_plan == "Smart" else "Smart"

            next_months = choose_duration_months(rng)
            precio = PLAN_PRICES[(current_plan, next_months)]

            # Posible pago rechazado antes de resolver o desistir
            if rng.random() < prof["pay_fail_prob"]:
                failed_m_id = f"MEM-{mem_seq:06d}"
                mem_seq += 1
                membresias_rows.append(
                    {
                        "membresia_id": failed_m_id,
                        "socio_simulado_id": socio_id,
                        "plan": current_plan,
                        "duracion_meses": next_months,
                        "fecha_registro": renew_attempt_date.isoformat(),
                        "fecha_inicio": renew_attempt_date.isoformat(),
                        "fecha_fin": add_months_days(renew_attempt_date, next_months).isoformat(),
                        "estado": "cancelada_por_fallo_pago",
                    }
                )
                pagos_rows.append(
                    {
                        "pago_id": f"PAG-{pay_seq:06d}",
                        "membresia_id": failed_m_id,
                        "socio_simulado_id": socio_id,
                        "fecha_pago": renew_attempt_date.isoformat(),
                        "monto": precio,
                        "estado_pago": "rechazado",
                    }
                )
                pay_seq += 1

                if rng.random() < prof["pay_resolve_prob"]:
                    renew_attempt_date = renew_attempt_date + timedelta(days=int(rng.integers(1, 6)))
                    if renew_attempt_date > end_date:
                        break
                else:
                    # No resuelve el pago: puede registrar baja definitiva o quedar sin cobertura
                    if rng.random() < 0.55:
                        b_date = renew_attempt_date + timedelta(days=int(rng.integers(3, 15)))
                        if b_date <= end_date:
                            fecha_baja = b_date
                            bajas_rows.append(
                                {
                                    "baja_id": f"BAJ-{baja_seq:05d}",
                                    "socio_simulado_id": socio_id,
                                    "fecha_baja": fecha_baja.isoformat(),
                                    "motivo": "impago",
                                }
                            )
                            baja_seq += 1
                    break

            ok_m_id = f"MEM-{mem_seq:06d}"
            mem_seq += 1
            f_fin_ok = add_months_days(renew_attempt_date, next_months)
            new_iv = MembershipInterval(
                membresia_id=ok_m_id,
                socio_id=socio_id,
                plan=current_plan,
                meses=next_months,
                fecha_inicio=renew_attempt_date,
                fecha_fin=f_fin_ok,
                estado="pagada",
            )
            paid_intervals.append(new_iv)
            membresias_rows.append(
                {
                    "membresia_id": ok_m_id,
                    "socio_simulado_id": socio_id,
                    "plan": current_plan,
                    "duracion_meses": next_months,
                    "fecha_registro": renew_attempt_date.isoformat(),
                    "fecha_inicio": renew_attempt_date.isoformat(),
                    "fecha_fin": f_fin_ok.isoformat(),
                    "estado": "pagada",
                }
            )
            pagos_rows.append(
                {
                    "pago_id": f"PAG-{pay_seq:06d}",
                    "membresia_id": ok_m_id,
                    "socio_simulado_id": socio_id,
                    "fecha_pago": renew_attempt_date.isoformat(),
                    "monto": precio,
                    "estado_pago": "aprobado",
                }
            )
            pay_seq += 1

        # Simular actividad diaria desde fecha_inscripcion hasta fecha_baja (o end_date)
        active_limit = min(end_date, fecha_baja - timedelta(days=1)) if fecha_baja else end_date
        if active_limit < fecha_inscripcion:
            continue

        # Definir pausas temporales (vacaciones/enfermedad) y cambios de rutina
        vacation_start: Optional[date] = None
        vacation_end: Optional[date] = None
        if ind_visit > 0.12 and rng.random() < 0.32:
            span = (active_limit - fecha_inscripcion).days
            if span > 70:
                v_off = int(rng.integers(25, span - 25))
                vacation_start = fecha_inscripcion + timedelta(days=v_off)
                vacation_end = vacation_start + timedelta(days=int(rng.integers(7, 21)))

        # Shock inesperado en algunos casos (trayectorias difíciles de anticipar)
        sudden_drop_day: Optional[date] = None
        if rng.random() < 0.12:
            span = (active_limit - fecha_inscripcion).days
            if span > 45:
                sudden_drop_day = fecha_inscripcion + timedelta(days=int(rng.integers(20, span - 10)))

        for cur_d in daterange(fecha_inscripcion, active_limit):
            days_since_join = (cur_d - fecha_inscripcion).days
            d_iso = cur_d.isoformat()

            # Uso diario de app (debe existir registro diario incluso si es 0)
            app_factor = 1.0
            if prof["drift_type"] == "declive":
                app_factor = max(0.25, 1.0 - days_since_join / 360.0)
            elif prof["drift_type"] == "mejora":
                app_factor = min(1.65, 0.70 + days_since_join / 240.0)
            if sudden_drop_day and cur_d >= sudden_drop_day:
                app_factor *= 0.25

            usos_hoy = int(rng.poisson(ind_app * app_factor)) if ind_app > 0 else 0
            uso_app_rows.append(
                {
                    "socio_simulado_id": socio_id,
                    "fecha": d_iso,
                    "cantidad_usos": usos_hoy,
                }
            )

            cov_iv = is_covered_on_day(paid_intervals, cur_d)
            if cov_iv is None:
                continue

            # Calcular probabilidad de asistencia del día
            p_vis = ind_visit
            if prof["drift_type"] == "declive":
                p_vis *= max(0.18, 1.0 - (days_since_join / 320.0))
            elif prof["drift_type"] == "mejora":
                p_vis *= min(1.85, 0.65 + (days_since_join / 210.0))
            elif prof["drift_type"] == "intermitente":
                cycle = np.sin(days_since_join / 18.0)
                p_vis *= 1.35 if cycle > 0 else 0.45

            if vacation_start and vacation_end and vacation_start <= cur_d <= vacation_end:
                p_vis *= 0.02

            if sudden_drop_day and cur_d >= sudden_drop_day:
                p_vis *= 0.15

            # Efecto día de semana (domingos menos asistencia)
            if cur_d.weekday() == 6:
                p_vis *= 0.55

            p_vis = float(np.clip(p_vis, 0.0, 0.92))

            # Posible reserva de clase
            reserved_attended = False
            if d_iso in sesiones_by_date and rng.random() < ind_class * 0.22:
                cand_indices = sesiones_by_date[d_iso]
                chosen_idx = int(rng.choice(cand_indices))
                cap = int(sesiones_df.at[chosen_idx, "aforo_maximo"])
                occ = int(sesiones_df.at[chosen_idx, "cupos_ocupados"])
                if occ < cap:
                    sesiones_df.at[chosen_idx, "cupos_ocupados"] = occ + 1
                    cancelada = int(rng.random() < 0.09)
                    if cancelada == 1:
                        estado_res = "cancelada"
                    else:
                        asistio_clase = rng.random() > prof["no_show_prob"]
                        estado_res = "asistida" if asistio_clase else "no_asistio"
                        if asistio_clase:
                            reserved_attended = True

                    reservas_rows.append(
                        {
                            "reserva_id": f"RES-{res_seq:06d}",
                            "sesion_id": sesiones_df.at[chosen_idx, "sesion_id"],
                            "socio_simulado_id": socio_id,
                            "fecha_sesion": d_iso,
                            "estado": estado_res,
                        }
                    )
                    res_seq += 1

            # Registro de ingreso al gimnasio (solo con membresía pagada vigente)
            asiste_hoy = reserved_attended or (rng.random() < p_vis)
            if asiste_hoy:
                # Algunos socios registran doble ingreso el mismo día ocasionalmente
                n_entradas = 2 if rng.random() < 0.04 else 1
                for k_ent in range(n_entradas):
                    hora_ent = "07:15:00" if k_ent == 0 else "18:45:00"
                    ingresos_rows.append(
                        {
                            "ingreso_id": f"ING-{ing_seq:07d}",
                            "socio_simulado_id": socio_id,
                            "membresia_id": cov_iv.membresia_id,
                            "fecha": d_iso,
                            "hora": hora_ent,
                        }
                    )
                    ing_seq += 1

                # Reclamo ocasional asociado a la experiencia en sede
                if rng.random() < prof["complaint_prob"]:
                    reclamos_rows.append(
                        {
                            "reclamo_id": f"REC-{rec_seq:05d}",
                            "socio_simulado_id": socio_id,
                            "fecha_reclamo": d_iso,
                            "categoria": str(
                                rng.choice(
                                    ["maquinas", "limpieza", "facturacion", "aforo_clases", "atencion"],
                                    p=[0.30, 0.20, 0.20, 0.15, 0.15],
                                )
                            ),
                        }
                    )
                    rec_seq += 1

    return {
        "socios": pd.DataFrame(socios_rows),
        "membresias": pd.DataFrame(membresias_rows),
        "pagos": pd.DataFrame(pagos_rows),
        "ingresos": pd.DataFrame(ingresos_rows),
        "clases_sesiones": sesiones_df,
        "reservas_clases": pd.DataFrame(reservas_rows),
        "uso_app": pd.DataFrame(uso_app_rows),
        "reclamos": pd.DataFrame(reclamos_rows),
        "bajas_definitivas": pd.DataFrame(bajas_rows),
    }


def get_sunday_cutoffs(start_date: date, end_date: date) -> List[date]:
    # Primer domingo con al menos 30 días de historial posible desde start_date
    first_candidate = start_date + timedelta(days=29)
    days_until_sunday = (6 - first_candidate.weekday()) % 7
    first_sunday = first_candidate + timedelta(days=days_until_sunday)

    # Último corte debe tener ventana futura completa de 60 días (corte + 60 <= end_date)
    last_allowed = end_date - timedelta(days=60)
    cutoffs = []
    cur = first_sunday
    while cur <= last_allowed:
        cutoffs.append(cur)
        cur += timedelta(days=7)
    return cutoffs


def build_training_windows(tables: Dict[str, pd.DataFrame], start_date: date, end_date: date) -> pd.DataFrame:
    socios = tables["socios"]
    membresias = tables["membresias"]
    pagos = tables["pagos"]
    ingresos = tables["ingresos"]
    reservas = tables["reservas_clases"]
    uso_app = tables["uso_app"]
    reclamos = tables["reclamos"]
    bajas = tables["bajas_definitivas"]

    cutoffs = get_sunday_cutoffs(start_date, end_date)

    # Indexar eventos por socio para construcción exacta y rápida
    baja_map: Dict[str, date] = {}
    if not bajas.empty:
        for _, r in bajas.iterrows():
            baja_map[r["socio_simulado_id"]] = date.fromisoformat(r["fecha_baja"])

    mem_by_socio: Dict[str, List[dict]] = {}
    for _, r in membresias.iterrows():
        mem_by_socio.setdefault(r["socio_simulado_id"], []).append(
            {
                "plan": r["plan"],
                "fecha_registro": date.fromisoformat(r["fecha_registro"]),
                "fecha_inicio": date.fromisoformat(r["fecha_inicio"]),
                "fecha_fin": date.fromisoformat(r["fecha_fin"]),
                "estado": r["estado"],
            }
        )

    rejected_pays_by_socio: Dict[str, List[date]] = {}
    if not pagos.empty:
        rej = pagos[pagos["estado_pago"] == "rechazado"]
        for _, r in rej.iterrows():
            rejected_pays_by_socio.setdefault(r["socio_simulado_id"], []).append(
                date.fromisoformat(r["fecha_pago"])
            )

    ing_dates_by_socio: Dict[str, set] = {}
    if not ingresos.empty:
        for _, r in ingresos.iterrows():
            ing_dates_by_socio.setdefault(r["socio_simulado_id"], set()).add(
                date.fromisoformat(r["fecha"])
            )

    res_valid_by_socio: Dict[str, List[date]] = {}
    if not reservas.empty:
        valid_res = reservas[reservas["estado"] != "cancelada"]
        for _, r in valid_res.iterrows():
            res_valid_by_socio.setdefault(r["socio_simulado_id"], []).append(
                date.fromisoformat(r["fecha_sesion"])
            )

    app_by_socio: Dict[str, Dict[date, int]] = {}
    if not uso_app.empty:
        for _, r in uso_app.iterrows():
            app_by_socio.setdefault(r["socio_simulado_id"], {})[
                date.fromisoformat(r["fecha"])
            ] = int(r["cantidad_usos"])

    rec_by_socio: Dict[str, List[date]] = {}
    if not reclamos.empty:
        for _, r in reclamos.iterrows():
            rec_by_socio.setdefault(r["socio_simulado_id"], []).append(
                date.fromisoformat(r["fecha_reclamo"])
            )

    dataset_rows = []

    for _, s_row in socios.iterrows():
        sid = s_row["socio_simulado_id"]
        f_insc = date.fromisoformat(s_row["fecha_inscripcion"])
        f_nac = date.fromisoformat(s_row["fecha_nacimiento"])
        genero_m = 1 if s_row["genero"] == "M" else 0
        f_baja = baja_map.get(sid)

        s_mems = mem_by_socio.get(sid, [])
        paid_mems = [m for m in s_mems if m["estado"] == "pagada"]
        paid_mems.sort(key=lambda x: (x["fecha_inicio"], x["fecha_fin"]))

        s_ing_dates = ing_dates_by_socio.get(sid, set())
        s_rej_pays = rejected_pays_by_socio.get(sid, [])
        s_res = res_valid_by_socio.get(sid, [])
        s_app = app_by_socio.get(sid, {})
        s_rec = rec_by_socio.get(sid, [])

        for corte in cutoffs:
            # 1. Requisito: 30 días completos de historial [corte - 29, corte]
            win_start_30 = corte - timedelta(days=29)
            if f_insc > win_start_30:
                continue

            # 2. El socio debe estar activo en la fecha de corte (sin baja previa o en corte)
            if f_baja is not None and f_baja <= corte:
                continue

            # 3. Verificar plan registrado válido hasta el corte (no pendientes ni canceladas)
            valid_plans_until_cut = [m for m in paid_mems if m["fecha_inicio"] <= corte]
            if not valid_plans_until_cut:
                continue
            ultimo_plan = valid_plans_until_cut[-1]["plan"]
            tipo_plan_smart = 1 if ultimo_plan == "Smart" else 0

            # --- CÁLCULO ESTRICTO DE LAS 11 VARIABLES DE ENTRADA (SOLO <= corte) ---
            edad = int((corte - f_nac).days // 365.25)
            edad = int(np.clip(edad, 14, 75))
            antiguedad_dias = int((corte - f_insc).days)

            # Días distintos con ingreso en últimos 30 días [corte - 29, corte]
            visitas_30_actual = sum(
                1 for d in s_ing_dates if win_start_30 <= d <= corte
            )
            visitas_semana = round(visitas_30_actual / 4.3, 1)

            # Días distintos en 30 días inmediatamente anteriores [corte - 59, corte - 30]
            prev_end_30 = corte - timedelta(days=30)
            prev_start_30 = corte - timedelta(days=59)
            visitas_30_anterior = sum(
                1 for d in s_ing_dates if prev_start_30 <= d <= prev_end_30
            )
            if visitas_30_anterior == 0:
                variacion_visitas = 60 if visitas_30_actual > 0 else 0
            else:
                pct_change = round(((visitas_30_actual - visitas_30_anterior) / visitas_30_anterior) * 100.0)
                variacion_visitas = int(np.clip(pct_change, -100, 60))

            # Días entre corte y última visita <= corte; si nunca asistió, días desde inscripción
            past_visits = [d for d in s_ing_dates if d <= corte]
            if past_visits:
                dias_ultima_visita = int((corte - max(past_visits)).days)
            else:
                dias_ultima_visita = antiguedad_dias

            # Pagos rechazados desde corte - 89 días hasta corte
            win_90_start = corte - timedelta(days=89)
            pagos_rechazados_3m = sum(1 for d in s_rej_pays if win_90_start <= d <= corte)

            # Reservas no canceladas últimos 30 días [corte - 29, corte]
            clases_reservadas_mes = sum(1 for d in s_res if win_start_30 <= d <= corte)

            # Suma de usos diarios de app en últimos 30 días [corte - 29, corte]
            uso_app_mes = sum(
                s_app.get(win_start_30 + timedelta(days=k), 0) for k in range(30)
            )

            # Reclamos desde corte - 179 días hasta corte
            win_180_start = corte - timedelta(days=179)
            reclamos_6m = sum(1 for d in s_rec if win_180_start <= d <= corte)

            # --- CÁLCULO DE LAS 3 VARIABLES OBJETIVO (HECHOS FUTUROS > corte) ---
            fut_1 = corte + timedelta(days=1)
            fut_30 = corte + timedelta(days=30)
            fut_60 = corte + timedelta(days=60)

            # 1. Adherencia (30 días posteriores: [corte + 1, corte + 30])
            visitas_fut_30 = sum(1 for d in s_ing_dates if fut_1 <= d <= fut_30)
            if visitas_fut_30 >= 15:
                adherencia = "Alta"
            elif visitas_fut_30 >= 7:
                adherencia = "Media"
            else:
                adherencia = "Baja"

            # Helper de cobertura diaria pagada
            def has_paid_coverage(day_check: date) -> bool:
                for m in paid_mems:
                    if m["fecha_inicio"] <= day_check <= m["fecha_fin"]:
                        return True
                return False

            # 2. Abandono (ventana 30 días posteriores: [corte + 1, corte + 30])
            baja_en_30 = (f_baja is not None) and (fut_1 <= f_baja <= fut_30)
            if baja_en_30:
                abandono = 1
            else:
                if has_paid_coverage(fut_30):
                    abandono = 0
                else:
                    # Buscar fin de última cobertura pagada <= fut_30
                    prior_ends = [
                        min(m["fecha_fin"], fut_30)
                        for m in paid_mems
                        if m["fecha_inicio"] <= fut_30
                    ]
                    if not prior_ends:
                        abandono = 1
                    else:
                        last_cov_end = max(prior_ends)
                        days_without_cov = (fut_30 - last_cov_end).days
                        abandono = 1 if days_without_cov > 7 else 0

            # 3. Permanencia (ventana 60 días posteriores: [corte + 1, corte + 60])
            baja_en_60 = (f_baja is not None) and (fut_1 <= f_baja <= fut_60)
            if baja_en_60 or not has_paid_coverage(fut_60):
                permanencia = 0
            else:
                # Contar racha continua sin cobertura que toca [fut_1, fut_60],
                # incluyendo si el hueco sin cobertura empezó antes del corte.
                max_gap = 0
                cur_gap = 0
                # Retroceder hasta donde empezó cualquier hueco activo en fut_1
                probe_start = fut_1
                while probe_start > f_insc and not has_paid_coverage(probe_start - timedelta(days=1)):
                    probe_start -= timedelta(days=1)

                d_iter = probe_start
                while d_iter <= fut_60:
                    if has_paid_coverage(d_iter):
                        cur_gap = 0
                    else:
                        cur_gap += 1
                        if cur_gap > max_gap:
                            max_gap = cur_gap
                    d_iter += timedelta(days=1)

                permanencia = 1 if max_gap <= 7 else 0

            dataset_rows.append(
                {
                    "socio_simulado_id": sid,
                    "fecha_corte": corte.isoformat(),
                    "edad": edad,
                    "antiguedad_dias": antiguedad_dias,
                    "visitas_semana": visitas_semana,
                    "variacion_visitas": variacion_visitas,
                    "dias_ultima_visita": dias_ultima_visita,
                    "pagos_rechazados_3m": pagos_rechazados_3m,
                    "clases_reservadas_mes": clases_reservadas_mes,
                    "uso_app_mes": uso_app_mes,
                    "reclamos_6m": reclamos_6m,
                    "genero_M": genero_m,
                    "tipo_plan_Smart": tipo_plan_smart,
                    "adherencia": adherencia,
                    "abandono": abandono,
                    "permanencia": permanencia,
                }
            )

    cols_order = (
        ["socio_simulado_id", "fecha_corte"]
        + FEATURE_COLUMNS
        + ["adherencia", "abandono", "permanencia"]
    )
    df_out = pd.DataFrame(dataset_rows)[cols_order]
    df_out = df_out.sort_values(["fecha_corte", "socio_simulado_id"]).reset_index(drop=True)
    return df_out


def main():
    parser = argparse.ArgumentParser(description="Generador sintético longitudinal v2 para gimnasio.")
    parser.add_argument("--n-socios", type=int, default=1600, help="Cantidad de socios sintéticos (mín. recomendado 1200).")
    parser.add_argument("--fecha-inicio", type=str, default="2023-01-01", help="Fecha inicio simulación YYYY-MM-DD.")
    parser.add_argument("--fecha-fin", type=str, default="2026-10-31", help="Fecha fin simulación YYYY-MM-DD.")
    parser.add_argument("--seed", type=int, default=202611, help="Semilla aleatoria fija.")
    parser.add_argument("--output-dir", type=str, default="datos_v2", help="Directorio de salida.")
    args = parser.parse_args()

    start_d = date.fromisoformat(args.fecha_inicio)
    end_d = date.fromisoformat(args.fecha_fin)
    out_dir = Path(args.output_dir)
    hist_dir = out_dir / "historial_auditable"
    hist_dir.mkdir(parents=True, exist_ok=True)

    tables = simulate_gym_history(
        n_socios=args.n_socios,
        start_date=start_d,
        end_date=end_d,
        seed=args.seed,
    )

    for name, df in tables.items():
        df.to_csv(hist_dir / f"{name}.csv", index=False)

    ventanas_df = build_training_windows(tables, start_date=start_d, end_date=end_d)
    ventanas_path = out_dir / "dataset_ventanas_v2.csv"
    ventanas_df.to_csv(ventanas_path, index=False)

    resumen = {
        "dataset_version": "longitudinal-v2",
        "outcome_rule_version": "future-30-60-v1",
        "seed": args.seed,
        "n_socios_configurados": args.n_socios,
        "fecha_inicio_simulacion": args.fecha_inicio,
        "fecha_fin_simulacion": args.fecha_fin,
        "total_filas_ventanas": int(len(ventanas_df)),
        "socios_unicos_en_ventanas": int(ventanas_df["socio_simulado_id"].nunique()),
        "rango_fechas_corte": [
            str(ventanas_df["fecha_corte"].min()),
            str(ventanas_df["fecha_corte"].max()),
        ],
        "distribucion_objetivos": {
            "adherencia": ventanas_df["adherencia"].value_counts().to_dict(),
            "abandono": ventanas_df["abandono"].value_counts().to_dict(),
            "permanencia": ventanas_df["permanencia"].value_counts().to_dict(),
        },
    }
    with open(out_dir / "simulador_resumen_v2.json", "w", encoding="utf-8") as f:
        json.dump(resumen, f, indent=2, ensure_ascii=False)

    print(f"[OK] Historial auditable guardado en: {hist_dir.resolve()}")
    print(f"[OK] Dataset de ventanas guardado en: {ventanas_path.resolve()} ({len(ventanas_df)} filas)")
    print(json.dumps(resumen["distribucion_objetivos"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()