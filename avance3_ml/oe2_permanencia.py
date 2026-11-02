# =============================================================
#  OE2 - AUMENTAR LA EFECTIVIDAD DE LOS PROGRAMAS DE FIDELIZACION
#  Pregunta: ¿este socio alcanzara la meta de permanencia de su plan?
#            (Plan Smart: 8 meses / Plan Black: 19 meses)
#  Variable objetivo: cumple_meta_permanencia (1 = si, 0 = no)
#  Algoritmo final: REGRESION LOGISTICA (se compara con arbol y Random Forest)
# =============================================================

import os
import joblib
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
                             roc_auc_score, confusion_matrix, ConfusionMatrixDisplay,
                             RocCurveDisplay, classification_report)

CARPETA = os.path.dirname(os.path.abspath(__file__))
OBJETIVO = "cumple_meta_permanencia"

# ---------- 1. CARGAR LOS DATOS ----------
df = pd.read_csv(os.path.join(CARPETA, "datasets", "socios_smartfit.csv"))
print("Primeras 5 filas del dataset:")
print(df.head(), "\n")

# X = todas las columnas que ayudan a predecir
# (quitamos el id y las 3 variables objetivo)
X = df.drop(columns=["id_socio", "abandono", "cumple_meta_permanencia", "nivel_adherencia"])
# las columnas de texto (genero, tipo_plan) se convierten en 0 y 1
X = pd.get_dummies(X, drop_first=True, dtype=int)
# Y = lo que queremos predecir
y = df[OBJETIVO]

# ---------- 2. DIVIDIR: 70 % para entrenar y 30 % para probar ----------
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.30, random_state=42, stratify=y)
print(f"Datos para entrenar: {len(X_train)}  |  Datos para probar: {len(X_test)}\n")

# ---------- 3. COMPARAR LOS 3 ALGORITMOS ----------
# StandardScaler pone todas las variables en la misma escala
# (asi la regresion logistica compara "manzanas con manzanas").
modelos = {
    "Arbol de decision": DecisionTreeClassifier(max_depth=4, random_state=42),
    "Random Forest": RandomForestClassifier(n_estimators=200, max_depth=6, min_samples_leaf=5,
                                            random_state=42),
    "Regresion logistica": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
}

filas = []
for nombre, modelo in modelos.items():
    modelo.fit(X_train, y_train)                 # entrenar
    pred = modelo.predict(X_test)                # predecir con datos de prueba
    prob = modelo.predict_proba(X_test)[:, 1]    # probabilidad de cumplir la meta
    filas.append({
        "Algoritmo": nombre,
        "Accuracy": accuracy_score(y_test, pred),
        "Precision": precision_score(y_test, pred),
        "Recall": recall_score(y_test, pred),
        "F1": f1_score(y_test, pred),
        "ROC-AUC": roc_auc_score(y_test, prob),
    })

comparacion = pd.DataFrame(filas).round(3)
print("=== COMPARACION DE LOS 3 ALGORITMOS (datos de prueba) ===")
print(comparacion.to_string(index=False), "\n")

# ---------- 4. MODELO FINAL: REGRESION LOGISTICA ----------
final = modelos["Regresion logistica"]
pred = final.predict(X_test)
prob = final.predict_proba(X_test)[:, 1]

print("=== MODELO FINAL: REGRESION LOGISTICA ===")
print(classification_report(y_test, pred, target_names=["No cumple", "Cumple meta"]))

# ¿Se aprendio los datos de memoria (sobreajuste)? Diferencia debe ser menor a 5 %
acc_train = accuracy_score(y_train, final.predict(X_train))
acc_test = accuracy_score(y_test, pred)
print(f"Accuracy entrenamiento: {acc_train:.3f}")
print(f"Accuracy prueba:        {acc_test:.3f}")
print(f"Diferencia:             {abs(acc_train - acc_test) * 100:.1f} %  "
      f"({'OK, sin sobreajuste' if abs(acc_train - acc_test) < 0.05 else 'OJO: posible sobreajuste'})\n")

# ---------- 5. GRAFICOS (se guardan en la carpeta "resultados") ----------
os.makedirs(os.path.join(CARPETA, "resultados"), exist_ok=True)

# 5.1 Matriz de confusion
ConfusionMatrixDisplay(confusion_matrix(y_test, pred),
                       display_labels=["No cumple", "Cumple meta"]).plot(cmap="Blues")
plt.title("OE2 - Matriz de confusion (Regresion logistica)")
plt.savefig(os.path.join(CARPETA, "resultados", "oe2_matriz_confusion.png"), dpi=120, bbox_inches="tight")

# 5.2 Peso de cada variable (coeficientes B1, B2, ... de la regresion logistica)
# Positivo (verde) = ayuda a que el socio se quede. Negativo (rojo) = lo aleja.
coef = pd.Series(final.named_steps["logisticregression"].coef_[0], index=X.columns).sort_values()
print("Coeficientes (peso de cada variable):")
print(coef.sort_values(ascending=False).round(3))
print("B0 (intercepto):", round(final.named_steps["logisticregression"].intercept_[0], 3), "\n")
plt.figure(figsize=(8, 5))
coef.plot(kind="barh", color=["firebrick" if c < 0 else "seagreen" for c in coef])
plt.axvline(0, color="black", linewidth=0.8)
plt.title("OE2 - Peso de cada variable (Regresion logistica)")
plt.tight_layout()
plt.savefig(os.path.join(CARPETA, "resultados", "oe2_importancia_variables.png"), dpi=120)

# 5.3 Curva ROC
RocCurveDisplay.from_predictions(y_test, prob, name="Regresion logistica")
plt.plot([0, 1], [0, 1], "k--")
plt.title("OE2 - Curva ROC")
plt.savefig(os.path.join(CARPETA, "resultados", "oe2_curva_roc.png"), dpi=120, bbox_inches="tight")

# guardar la tabla de comparacion para el informe
comparacion.to_csv(os.path.join(CARPETA, "resultados", "oe2_comparacion.csv"), index=False)

# ---------- 6. GUARDAR EL MODELO ENTRENADO (para la pagina web) ----------
os.makedirs(os.path.join(CARPETA, "modelos"), exist_ok=True)
joblib.dump({"modelo": final, "columnas": list(X.columns)},
            os.path.join(CARPETA, "modelos", "modelo_oe2_permanencia.pkl"))
print("Modelo guardado en modelos/modelo_oe2_permanencia.pkl")
print("Graficos guardados en la carpeta resultados/")
print(">> Cierra las ventanas de los graficos para continuar con la prediccion.\n")
plt.show()

# ---------- 7. PREDECIR SOCIOS NUEVOS (tu escribes los datos) ----------
def pedir_numero(texto, minimo, maximo=None):
    """Pide un numero entero. Si escribes algo invalido, lo vuelve a pedir.
    maximo=None significa que no hay limite superior."""
    while True:
        valor = input(texto + ": ").strip()
        if valor.isdigit():
            numero = int(valor)
            if numero >= minimo and (maximo is None or numero <= maximo):
                return numero
        if maximo is None:
            print(f"   -> Escribe un numero entero desde {minimo}.")
        else:
            print(f"   -> Escribe un numero entero entre {minimo} y {maximo}.")

def pedir_opcion(texto, opciones):
    """opciones = {"letra o palabra que acepta": "valor final"}.
    Acepta mayusculas o minusculas."""
    while True:
        valor = input(texto + ": ").strip().lower()
        if valor in opciones:
            return opciones[valor]
        print("   -> Opcion no valida, intenta de nuevo.")

def pedir_socio():
    print("\nIngresa los datos del socio:")
    visitas_mes = pedir_numero("Visitas este mes (0 a 31)", 0, 31)
    visitas_mes_anterior = pedir_numero("Visitas el mes pasado (0 a 31)", 0, 31)
    if visitas_mes_anterior > 0:
        variacion = round((visitas_mes - visitas_mes_anterior) / visitas_mes_anterior * 100)
    else:
        variacion = 0 if visitas_mes == 0 else 60
    variacion = max(-100, min(60, variacion))
    socio = {
        "edad": pedir_numero("Edad (minimo 14)", 14),
        "antiguedad_dias": pedir_numero("Dias desde que se inscribio", 0),
        # el modelo usa el PROMEDIO por semana: visitas del mes / 4.3 semanas
        "visitas_semana": round(visitas_mes / 4.3, 1),
        "variacion_visitas": variacion,
        "dias_ultima_visita": pedir_numero("Dias desde su ultima visita (0 = hoy)", 0),
        # se cobra 1 vez al mes, por eso en 3 meses hay como maximo 3 rechazos
        "pagos_rechazados_3m": pedir_numero("Pagos rechazados en los ultimos 3 meses (0 a 3)", 0, 3),
        "clases_reservadas_mes": pedir_numero("Clases grupales reservadas este mes (0 a 30)", 0, 30),
        "uso_app_mes": pedir_numero("Veces que uso la app este mes (0 a 30)", 0, 30),
        "reclamos_6m": pedir_numero("Reclamos en los ultimos 6 meses", 0),
        "genero_M": 1 if pedir_opcion("Genero (M/F)", {"m": "M", "f": "F"}) == "M" else 0,
        "tipo_plan_Smart": 1 if pedir_opcion("Plan (S = Smart / B = Black)",
                                             {"s": "Smart", "smart": "Smart",
                                              "b": "Black", "black": "Black"}) == "Smart" else 0,
    }
    # resumen en numeros enteros (el porcentaje solo lo usa el modelo por dentro)
    diferencia = visitas_mes - visitas_mes_anterior
    if diferencia < 0:
        cambio = f"vino {-diferencia} veces menos que el mes pasado"
    elif diferencia > 0:
        cambio = f"vino {diferencia} veces mas que el mes pasado"
    else:
        cambio = "vino las mismas veces que el mes pasado"
    print(f"   (Resumen: {cambio})")
    return socio

print("=== PREDECIR SOCIOS NUEVOS ===")
while True:
    socio = pedir_socio()
    nuevo = pd.DataFrame([socio])[X.columns]          # mismas columnas y mismo orden
    p = final.predict_proba(nuevo)[0, 1]
    print(f"\nProbabilidad de cumplir la meta de permanencia: {p * 100:.1f} %")
    if p >= 0.5:
        print("Prediccion: SI llegara a la meta. Mantener beneficios normales.")
    else:
        print("Prediccion: NO llegara a la meta. Incluirlo en el programa de fidelizacion.")
    if input("\nPredecir otro socio? (s/n): ").strip().lower() != "s":
        print("Fin del programa.")
        break
