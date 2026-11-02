# =============================================================
#  OE1 - ESCALAR EL USO DE ANALITICA PREDICTIVA
#  Pregunta: ¿que nivel de adherencia (compromiso) tendra este socio el proximo mes?
#  Variable objetivo: nivel_adherencia (Alta / Media / Baja)
#  Algoritmo final: ARBOL DE DECISION (se compara con Random Forest y logistica)
#  Sirve para clasificar al 100 % de los socios activos (KPI del OE1).
# =============================================================

import os
import joblib
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier, plot_tree, export_text
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score,
                             roc_auc_score, confusion_matrix, ConfusionMatrixDisplay,
                             classification_report)

CARPETA = os.path.dirname(os.path.abspath(__file__))
OBJETIVO = "nivel_adherencia"
CLASES = ["Alta", "Baja", "Media"]   # orden alfabetico, asi las ordena scikit-learn

# ---------- 1. CARGAR LOS DATOS ----------
df = pd.read_csv(os.path.join(CARPETA, "datasets", "socios_smartfit.csv"))
print("Primeras 5 filas del dataset:")
print(df.head(), "\n")

X = df.drop(columns=["id_socio", "abandono", "cumple_meta_permanencia", "nivel_adherencia"])
X = pd.get_dummies(X, drop_first=True, dtype=int)
y = df[OBJETIVO]
print("Cantidad de socios por nivel:")
print(y.value_counts(), "\n")

# ---------- 2. DIVIDIR: 70 % para entrenar y 30 % para probar ----------
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.30, random_state=42, stratify=y)
print(f"Datos para entrenar: {len(X_train)}  |  Datos para probar: {len(X_test)}\n")

# ---------- 3. COMPARAR LOS 3 ALGORITMOS ----------
# Aqui hay 3 clases (Alta, Media, Baja). Las metricas se promedian entre las 3 ("macro").
modelos = {
    "Arbol de decision": DecisionTreeClassifier(max_depth=4, random_state=42),
    "Random Forest": RandomForestClassifier(n_estimators=200, max_depth=6, min_samples_leaf=5,
                                            random_state=42),
    "Regresion logistica": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
}

filas = []
for nombre, modelo in modelos.items():
    modelo.fit(X_train, y_train)
    pred = modelo.predict(X_test)
    prob = modelo.predict_proba(X_test)
    filas.append({
        "Algoritmo": nombre,
        "Accuracy": accuracy_score(y_test, pred),
        "Precision": precision_score(y_test, pred, average="macro"),
        "Recall": recall_score(y_test, pred, average="macro"),
        "F1": f1_score(y_test, pred, average="macro"),
        "ROC-AUC": roc_auc_score(y_test, prob, multi_class="ovr"),
    })

comparacion = pd.DataFrame(filas).round(3)
print("=== COMPARACION DE LOS 3 ALGORITMOS (datos de prueba) ===")
print(comparacion.to_string(index=False), "\n")

# ---------- 4. MODELO FINAL: ARBOL DE DECISION ----------
final = modelos["Arbol de decision"]
pred = final.predict(X_test)

print("=== MODELO FINAL: ARBOL DE DECISION ===")
print(classification_report(y_test, pred))

acc_train = accuracy_score(y_train, final.predict(X_train))
acc_test = accuracy_score(y_test, pred)
print(f"Accuracy entrenamiento: {acc_train:.3f}")
print(f"Accuracy prueba:        {acc_test:.3f}")
print(f"Diferencia:             {abs(acc_train - acc_test) * 100:.1f} %  "
      f"({'OK, sin sobreajuste' if abs(acc_train - acc_test) < 0.05 else 'OJO: posible sobreajuste'})\n")

# Las reglas que aprendio el arbol, en texto (se pueden leer como "si... entonces...")
print("Reglas aprendidas por el arbol:")
print(export_text(final, feature_names=list(X.columns)))

# ---------- 5. GRAFICOS ----------
os.makedirs(os.path.join(CARPETA, "resultados"), exist_ok=True)

# 5.1 Matriz de confusion (3 x 3)
ConfusionMatrixDisplay(confusion_matrix(y_test, pred, labels=CLASES),
                       display_labels=CLASES).plot(cmap="Greens")
plt.title("OE1 - Matriz de confusion (Arbol de decision)")
plt.savefig(os.path.join(CARPETA, "resultados", "oe1_matriz_confusion.png"), dpi=120, bbox_inches="tight")

# 5.2 Importancia de las variables
importancia = pd.Series(final.feature_importances_, index=X.columns).sort_values()
print("Importancia de cada variable:")
print(importancia.sort_values(ascending=False).round(3), "\n")
plt.figure(figsize=(8, 5))
importancia.plot(kind="barh", color="seagreen")
plt.title("OE1 - Importancia de las variables (Arbol de decision)")
plt.tight_layout()
plt.savefig(os.path.join(CARPETA, "resultados", "oe1_importancia_variables.png"), dpi=120)

# 5.3 Dibujo del arbol (primeros 3 niveles para que se lea)
plt.figure(figsize=(18, 8))
plot_tree(final, feature_names=list(X.columns), class_names=list(final.classes_),
          filled=True, max_depth=3, fontsize=8)
plt.title("OE1 - Arbol de decision (primeros 3 niveles)")
plt.savefig(os.path.join(CARPETA, "resultados", "oe1_arbol.png"), dpi=120, bbox_inches="tight")

comparacion.to_csv(os.path.join(CARPETA, "resultados", "oe1_comparacion.csv"), index=False)

# ---------- 6. GUARDAR EL MODELO ENTRENADO ----------
os.makedirs(os.path.join(CARPETA, "modelos"), exist_ok=True)
joblib.dump({"modelo": final, "columnas": list(X.columns)},
            os.path.join(CARPETA, "modelos", "modelo_oe1_adherencia.pkl"))
print("Modelo guardado en modelos/modelo_oe1_adherencia.pkl")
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
    nivel = final.predict(nuevo)[0]
    probs = final.predict_proba(nuevo)[0]
    print(f"\nNivel de adherencia previsto: {nivel.upper()}")
    for clase, p in zip(final.classes_, probs):
        print(f"  {clase}: {p * 100:.1f} %")
    if input("\nPredecir otro socio? (s/n): ").strip().lower() != "s":
        print("Fin del programa.")
        break
