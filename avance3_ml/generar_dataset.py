# =============================================================
#  GENERADOR DEL DATASET SIMULADO - SMART FIT MALL DEL SUR
#  Crea 1500 socios inventados (datos simulados) con:
#   - 11 variables predictoras (las "X")
#   - 3 variables objetivo (las "Y"), una por objetivo estrategico:
#       abandono                -> OE4 (Random Forest)
#       cumple_meta_permanencia -> OE2 (Regresion logistica)
#       nivel_adherencia        -> OE1 (Arbol de decision)
#  Guarda el resultado en CSV y en Excel dentro de la carpeta "datasets".
# =============================================================

import os
import numpy as np
import pandas as pd

np.random.seed(42)          # semilla: hace que siempre salgan los mismos datos
N = 1500                    # cantidad de socios

# ---------- 1. VARIABLES PREDICTORAS (X) ----------
# edad: minimo 14 años; la mayoria entre 20 y 40, algunos mayores de 60
edad = np.clip(np.random.normal(30, 10, N), 14, 75).round(0).astype(int)
genero = np.random.choice(["M", "F"], N)
tipo_plan = np.random.choice(["Smart", "Black"], N, p=[0.7, 0.3])
antiguedad_dias = np.random.randint(15, 1100, N)

# visitas por semana en el ultimo mes (entre 0 y 6)
visitas_semana = np.clip(np.random.gamma(2.2, 1.1, N), 0, 6).round(1)

# cambio de visitas frente al mes anterior, en % (negativo = viene menos)
variacion_visitas = np.clip(np.random.normal(-5, 30, N), -100, 60).round(0)

# dias desde su ultima visita (si va poco, hace mas dias que no va)
dias_ultima_visita = np.clip(
    np.random.exponential(20 / (visitas_semana + 1), N) + np.random.randint(0, 4, N), 0, 60
).round(0)

pagos_rechazados_3m = np.random.choice([0, 1, 2, 3], N, p=[0.65, 0.2, 0.1, 0.05])
clases_reservadas_mes = np.clip(np.random.poisson(visitas_semana * 1.2), 0, 15)
uso_app_mes = np.clip(np.random.poisson(4 + visitas_semana * 2), 0, 30)
reclamos_6m = np.random.choice([0, 1, 2, 3, 4, 5, 6], N, p=[0.68, 0.17, 0.08, 0.04, 0.02, 0.007, 0.003])

es_black = (tipo_plan == "Black").astype(int)

# ---------- 2. VARIABLE OBJETIVO OE4: abandono (1 = si, 0 = no) ----------
# Reglas que se COMBINAN entre si (esto le conviene a Random Forest).
riesgo = np.zeros(N)
riesgo += np.where((dias_ultima_visita > 15) & (variacion_visitas < -20), 2.6, 0)
riesgo += np.where((pagos_rechazados_3m >= 2) & (es_black == 0), 2.2, 0)
riesgo += np.where((antiguedad_dias < 120) & (visitas_semana < 1.5), 2.0, 0)
riesgo += np.where((reclamos_6m >= 2) & (uso_app_mes < 6), 1.6, 0)
riesgo += np.where(visitas_semana < 1, 1.0, 0)
riesgo += np.where((edad < 25) & (pagos_rechazados_3m >= 1), 0.9, 0)
riesgo += np.where((clases_reservadas_mes == 0) & (antiguedad_dias < 365), 0.8, 0)
riesgo -= np.where((es_black == 1) & (visitas_semana >= 3), 1.2, 0)
prob_abandono = 1 / (1 + np.exp(-(riesgo - 1.6) * 2.5))
abandono = (np.random.rand(N) < prob_abandono).astype(int)

# ---------- 3. VARIABLE OBJETIVO OE2: cumple_meta_permanencia (1 = si, 0 = no) ----------
# Cada variable suma o resta "puntos" de forma gradual (esto le conviene a la regresion logistica).
puntaje = (
    -2.0
    + 0.55 * visitas_semana
    + 0.10 * clases_reservadas_mes
    + 0.05 * uso_app_mes
    - 0.80 * pagos_rechazados_3m
    - 0.45 * reclamos_6m
    + 0.60 * es_black
    + 0.015 * (edad - 30)
    + 0.008 * variacion_visitas
)
prob_meta = 1 / (1 + np.exp(-puntaje * 2.2))
cumple_meta_permanencia = (np.random.rand(N) < prob_meta).astype(int)

# ---------- 4. VARIABLE OBJETIVO OE1: nivel_adherencia (Alta / Media / Baja) ----------
# Reglas claras de corte (esto le conviene al arbol de decision).
nivel_adherencia = np.where(
    (visitas_semana < 1.5) | (dias_ultima_visita > 21), "Baja",
    np.where((visitas_semana >= 3.0) & (clases_reservadas_mes >= 3), "Alta", "Media"),
)
# ruido: al 8 % de los socios le cambiamos el nivel al azar (la vida real no es perfecta)
cambiar = np.random.rand(N) < 0.08
nivel_adherencia[cambiar] = np.random.choice(["Alta", "Media", "Baja"], cambiar.sum())

# ---------- 5. ARMAR LA TABLA Y GUARDAR ----------
df = pd.DataFrame({
    "id_socio": [f"S{i:04d}" for i in range(1, N + 1)],
    "edad": edad,
    "genero": genero,
    "tipo_plan": tipo_plan,
    "antiguedad_dias": antiguedad_dias,
    "visitas_semana": visitas_semana,
    "variacion_visitas": variacion_visitas.astype(int),
    "dias_ultima_visita": dias_ultima_visita.astype(int),
    "pagos_rechazados_3m": pagos_rechazados_3m,
    "clases_reservadas_mes": clases_reservadas_mes,
    "uso_app_mes": uso_app_mes,
    "reclamos_6m": reclamos_6m,
    "abandono": abandono,
    "cumple_meta_permanencia": cumple_meta_permanencia,
    "nivel_adherencia": nivel_adherencia,
})

# la carpeta "datasets" se crea al lado de este archivo .py
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datasets")
os.makedirs(CARPETA, exist_ok=True)
df.to_csv(os.path.join(CARPETA, "socios_smartfit.csv"), index=False, encoding="utf-8")
df.to_excel(os.path.join(CARPETA, "socios_smartfit.xlsx"), index=False)

print("Dataset creado con", len(df), "socios")
print(df.head())
print("\nAbandono (1 = si):\n", df["abandono"].value_counts())
print("\nCumple meta de permanencia (1 = si):\n", df["cumple_meta_permanencia"].value_counts())
print("\nNivel de adherencia:\n", df["nivel_adherencia"].value_counts())
