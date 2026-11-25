import argparse
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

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


def compute_sha256(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def split_cohort_and_time(
    df: pd.DataFrame,
    seed: int,
    gap_days: int = 63,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Particiona el dataset asegurando:
    1) Cero solapamiento de socios entre train, val y test (cohortes disjuntas).
    2) Separación temporal estricta con margen >= 60 días entre ventanas futuras
       de train -> val y de val -> test.
    """
    rng = np.random.default_rng(seed)
    df = df.copy()
    df["corte_dt"] = pd.to_datetime(df["fecha_corte"]).dt.date

    # Ordenar fechas de corte únicas para establecer fronteras temporales limpias
    unique_dates = sorted(df["corte_dt"].unique())
    min_dt, max_dt = unique_dates[0], unique_dates[-1]
    total_span = (max_dt - min_dt).days

    # Definir puntos de corte temporales aproximados: 65% train, 17.5% val, 17.5% test
    train_end_dt = min_dt + timedelta(days=int(total_span * 0.62))
    val_start_dt = train_end_dt + timedelta(days=gap_days)
    val_end_dt = val_start_dt + timedelta(days=int(total_span * 0.16))
    test_start_dt = val_end_dt + timedelta(days=gap_days)

    if test_start_dt >= max_dt:
        raise ValueError(
            "El rango temporal del dataset es demasiado corto para mantener dos brechas de >= 60 días."
        )

    # Identificar qué socios tienen presencia en el bloque final (cohorte de prueba),
    # en el bloque intermedio (cohorte de validación) y en el bloque inicial (entrenamiento).
    socios_test_candidates = set(df[df["corte_dt"] >= test_start_dt]["socio_simulado_id"].unique())
    # Reservar una cohorte nueva y exclusiva para test (ej. ~22% de todos los socios)
    all_socios = np.array(sorted(df["socio_simulado_id"].unique()))
    n_total_socios = len(all_socios)

    # Priorizar socios inscritos recientemente para la cohorte final de prueba
    first_seen = df.groupby("socio_simulado_id")["corte_dt"].min().sort_values()
    n_test_socios = max(150, int(n_total_socios * 0.22))
    n_val_socios = max(150, int(n_total_socios * 0.18))

    test_socios = set(first_seen.index[-n_test_socios:])
    remaining_after_test = [s for s in first_seen.index if s not in test_socios]

    # De los restantes, seleccionar cohorte de validación entre quienes tienen filas en [val_start_dt, val_end_dt]
    val_eligible = [
        s
        for s in remaining_after_test
        if s in set(df[(df["corte_dt"] >= val_start_dt) & (df["corte_dt"] <= val_end_dt)]["socio_simulado_id"])
    ]
    rng.shuffle(val_eligible)
    val_socios = set(val_eligible[:n_val_socios])
    train_socios = set(remaining_after_test) - val_socios

    train_df = df[
        (df["socio_simulado_id"].isin(train_socios)) & (df["corte_dt"] <= train_end_dt)
    ].copy()
    val_df = df[
        (df["socio_simulado_id"].isin(val_socios))
        & (df["corte_dt"] >= val_start_dt)
        & (df["corte_dt"] <= val_end_dt)
    ].copy()
    test_df = df[
        (df["socio_simulado_id"].isin(test_socios)) & (df["corte_dt"] >= test_start_dt)
    ].copy()

    # Verificaciones estrictas de aislamiento
    assert len(set(train_df["socio_simulado_id"]) & set(val_df["socio_simulado_id"])) == 0
    assert len(set(train_df["socio_simulado_id"]) & set(test_df["socio_simulado_id"])) == 0
    assert len(set(val_df["socio_simulado_id"]) & set(test_df["socio_simulado_id"])) == 0

    gap_train_val = (val_df["corte_dt"].min() - train_df["corte_dt"].max()).days
    gap_val_test = (test_df["corte_dt"].min() - val_df["corte_dt"].max()).days
    assert gap_train_val >= 60, f"Brecha train-val insuficiente: {gap_train_val} días"
    assert gap_val_test >= 60, f"Brecha val-test insuficiente: {gap_val_test} días"

    split_info = {
        "gap_dias_train_val": int(gap_train_val),
        "gap_dias_val_test": int(gap_val_test),
        "train": {
            "socios_unicos": int(train_df["socio_simulado_id"].nunique()),
            "filas": int(len(train_df)),
            "periodo": [str(train_df["corte_dt"].min()), str(train_df["corte_dt"].max())],
        },
        "validacion": {
            "socios_unicos": int(val_df["socio_simulado_id"].nunique()),
            "filas": int(len(val_df)),
            "periodo": [str(val_df["corte_dt"].min()), str(val_df["corte_dt"].max())],
        },
        "prueba": {
            "socios_unicos": int(test_df["socio_simulado_id"].nunique()),
            "filas": int(len(test_df)),
            "periodo": [str(test_df["corte_dt"].min()), str(test_df["corte_dt"].max())],
        },
    }

    for part in (train_df, val_df, test_df):
        part.drop(columns=["corte_dt"], inplace=True)

    return train_df, val_df, test_df, split_info


def evaluate_classification(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: List[Any],
    target_name: str,
) -> Dict[str, Any]:
    acc = float(accuracy_score(y_true, y_pred))
    f1_macro = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    prec, rec, f1_cls, sup = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=labels)

    # Baseline: predecir siempre la clase mayoritaria real de y_true
    vals, counts = np.unique(y_true, return_counts=True)
    majority_class = vals[int(np.argmax(counts))]
    y_maj = np.full_like(y_true, fill_value=majority_class)
    maj_acc = float(accuracy_score(y_true, y_maj))
    maj_f1_macro = float(f1_score(y_true, y_maj, labels=labels, average="macro", zero_division=0))

    per_class = {}
    for idx, lbl in enumerate(labels):
        per_class[str(lbl)] = {
            "precision": round(float(prec[idx]), 4),
            "recall": round(float(rec[idx]), 4),
            "f1": round(float(f1_cls[idx]), 4),
            "soporte": int(sup[idx]),
        }

    result: Dict[str, Any] = {
        "distribucion_real": {str(lbl): int(np.sum(y_true == lbl)) for lbl in labels},
        "distribucion_predicha": {str(lbl): int(np.sum(y_pred == lbl)) for lbl in labels},
        "etiquetas_matriz": [str(lbl) for lbl in labels],
        "matriz_confusion": cm.tolist(),
        "exactitud": round(acc, 4),
        "f1_macro": round(f1_macro, 4),
        "metricas_por_clase": per_class,
        "baseline_clase_mayoritaria": {
            "clase_mayoritaria": str(majority_class),
            "exactitud": round(maj_acc, 4),
            "f1_macro": round(maj_f1_macro, 4),
            "ganancia_f1_macro_vs_baseline": round(f1_macro - maj_f1_macro, 4),
        },
    }

    if target_name == "abandono":
        # labels = [0, 1] -> TN=cm[0,0], FP=cm[0,1], FN=cm[1,0], TP=cm[1,1]
        tp = int(cm[1, 1])
        fn = int(cm[1, 0])
        fp = int(cm[0, 1])
        tn = int(cm[0, 0])
        result["conteo_operativo_abandono"] = {
            "abandonos_detectados_TP": tp,
            "abandonos_omitidos_FN": fn,
            "falsas_alertas_FP": fp,
            "verdaderos_negativos_TN": tn,
        }

    if target_name == "permanencia":
        # labels = [0, 1], donde 0 = "No cumple meta"
        no_cumple_detectados = int(cm[0, 0])
        no_cumple_omitidos = int(cm[0, 1])
        falsas_alertas_no_cumple = int(cm[1, 0])
        cumple_correctos = int(cm[1, 1])
        result["conteo_operativo_permanencia"] = {
            "no_cumple_meta_detectados_TP_clase0": no_cumple_detectados,
            "no_cumple_meta_omitidos_FN_clase0": no_cumple_omitidos,
            "falsas_alertas_no_cumple_FP_clase0": falsas_alertas_no_cumple,
            "cumple_meta_correctos_TN_clase0": cumple_correctos,
        }

    return result


def predict_with_threshold(model: Any, X: pd.DataFrame, positive_class: int, threshold: float) -> np.ndarray:
    classes = list(model.classes_)
    pos_idx = classes.index(positive_class)
    neg_class = [c for c in classes if c != positive_class][0]
    probs = model.predict_proba(X)[:, pos_idx]
    return np.where(probs >= threshold, positive_class, neg_class)


def compute_input_limits(df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
    limits = {}
    for col in FEATURE_COLUMNS:
        s = df[col]
        limits[col] = {
            "min_observado": float(s.min()),
            "p05": float(np.percentile(s, 5)),
            "mediana": float(np.median(s)),
            "p95": float(np.percentile(s, 95)),
            "max_observado": float(s.max()),
        }
    return limits


def train_and_select_adherencia(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_val: pd.DataFrame,
    y_val: np.ndarray,
    seed: int,
) -> Tuple[DecisionTreeClassifier, Dict[str, Any]]:
    labels = ["Alta", "Media", "Baja"]
    grid = [
        {"criterion": "gini", "max_depth": 4, "min_samples_leaf": 25},
        {"criterion": "gini", "max_depth": 5, "min_samples_leaf": 20},
        {"criterion": "gini", "max_depth": 6, "min_samples_leaf": 15},
        {"criterion": "gini", "max_depth": 7, "min_samples_leaf": 15},
        {"criterion": "gini", "max_depth": 8, "min_samples_leaf": 10},
    ]

    best_score = -1.0
    best_model = None
    best_params = None
    history = []

    for params in grid:
        clf = DecisionTreeClassifier(
            criterion=params["criterion"],
            max_depth=params["max_depth"],
            min_samples_leaf=params["min_samples_leaf"],
            random_state=seed,
        )
        clf.fit(X_train, y_train)
        pred_val = clf.predict(X_val)
        f1_m = float(f1_score(y_val, pred_val, labels=labels, average="macro", zero_division=0))
        history.append({**params, "val_f1_macro": round(f1_m, 4)})
        if f1_m > best_score:
            best_score = f1_m
            best_model = clf
            best_params = params

    assert best_model is not None and best_params is not None
    return best_model, {
        "algoritmo": "DecisionTreeClassifier",
        "hiperparametros_seleccionados": best_params,
        "exploracion_validacion": history,
    }


def train_and_select_abandono(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_val: pd.DataFrame,
    y_val: np.ndarray,
    seed: int,
) -> Tuple[RandomForestClassifier, float, Dict[str, Any]]:
    grid = [
        {"n_estimators": 200, "max_depth": 6, "class_weight": None},
        {"n_estimators": 200, "max_depth": 8, "class_weight": None},
        {"n_estimators": 300, "max_depth": 8, "class_weight": "balanced"},
        {"n_estimators": 300, "max_depth": 10, "class_weight": "balanced_subsample"},
    ]

    best_score = -1.0
    best_model = None
    best_params = None
    history = []

    for params in grid:
        clf = RandomForestClassifier(
            n_estimators=params["n_estimators"],
            max_depth=params["max_depth"],
            class_weight=params["class_weight"],
            min_samples_leaf=10,
            random_state=seed,
            n_jobs=-1,
        )
        clf.fit(X_train, y_train)
        pred_val = clf.predict(X_val)
        f1_m = float(f1_score(y_val, pred_val, labels=[0, 1], average="macro", zero_division=0))
        history.append({**params, "val_f1_macro_umbral_0_5": round(f1_m, 4)})
        if f1_m > best_score:
            best_score = f1_m
            best_model = clf
            best_params = params

    assert best_model is not None and best_params is not None

    # Selección de umbral exclusivamente en validación (buscando equilibrio entre recall de abandono y falsas alertas)
    thresholds = [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]
    best_th = 0.50
    best_th_f1 = -1.0
    th_tradeoff = []

    for th in thresholds:
        y_val_th = predict_with_threshold(best_model, X_val, positive_class=1, threshold=th)
        ev = evaluate_classification(y_val, y_val_th, labels=[0, 1], target_name="abandono")
        f1_m = ev["f1_macro"]
        op = ev["conteo_operativo_abandono"]
        th_tradeoff.append(
            {
                "umbral": th,
                "val_f1_macro": f1_m,
                "val_recall_abandono": ev["metricas_por_clase"]["1"]["recall"],
                "val_precision_abandono": ev["metricas_por_clase"]["1"]["precision"],
                "detectados_TP": op["abandonos_detectados_TP"],
                "omitidos_FN": op["abandonos_omitidos_FN"],
                "falsas_alertas_FP": op["falsas_alertas_FP"],
            }
        )
        if f1_m > best_th_f1:
            best_th_f1 = f1_m
            best_th = th

    return best_model, best_th, {
        "algoritmo": "RandomForestClassifier",
        "hiperparametros_seleccionados": best_params,
        "umbral_seleccionado": best_th,
        "exploracion_hiperparametros_validacion": history,
        "intercambio_umbrales_validacion": th_tradeoff,
    }


def train_and_select_permanencia(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_val: pd.DataFrame,
    y_val: np.ndarray,
    seed: int,
) -> Tuple[Pipeline, float, Dict[str, Any]]:
    grid = [
        {"C": 0.1, "class_weight": None, "max_iter": 1000},
        {"C": 1.0, "class_weight": None, "max_iter": 1000},
        {"C": 5.0, "class_weight": None, "max_iter": 1000},
        {"C": 0.5, "class_weight": "balanced", "max_iter": 1000},
        {"C": 1.0, "class_weight": "balanced", "max_iter": 1000},
    ]

    best_score = -1.0
    best_pipe = None
    best_params = None
    history = []

    for params in grid:
        pipe = Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "clf",
                    LogisticRegression(
                        C=params["C"],
                        class_weight=params["class_weight"],
                        max_iter=params["max_iter"],
                        random_state=seed,
                    ),
                ),
            ]
        )
        pipe.fit(X_train, y_train)
        pred_val = pipe.predict(X_val)
        f1_m = float(f1_score(y_val, pred_val, labels=[0, 1], average="macro", zero_division=0))
        history.append({**params, "val_f1_macro_umbral_0_5": round(f1_m, 4)})
        if f1_m > best_score:
            best_score = f1_m
            best_pipe = pipe
            best_params = params

    assert best_pipe is not None and best_params is not None

    # Selección de umbral sobre P(permanencia == 1) en validación
    thresholds = [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65]
    best_th = 0.50
    best_th_f1 = -1.0
    th_tradeoff = []

    for th in thresholds:
        y_val_th = predict_with_threshold(best_pipe, X_val, positive_class=1, threshold=th)
        ev = evaluate_classification(y_val, y_val_th, labels=[0, 1], target_name="permanencia")
        f1_m = ev["f1_macro"]
        op = ev["conteo_operativo_permanencia"]
        th_tradeoff.append(
            {
                "umbral_prob_cumple_meta": th,
                "val_f1_macro": f1_m,
                "val_recall_no_cumple_0": ev["metricas_por_clase"]["0"]["recall"],
                "val_precision_no_cumple_0": ev["metricas_por_clase"]["0"]["precision"],
                "no_cumple_detectados": op["no_cumple_meta_detectados_TP_clase0"],
                "no_cumple_omitidos": op["no_cumple_meta_omitidos_FN_clase0"],
                "falsas_alertas_no_cumple": op["falsas_alertas_no_cumple_FP_clase0"],
            }
        )
        if f1_m > best_th_f1:
            best_th_f1 = f1_m
            best_th = th

    return best_pipe, best_th, {
        "algoritmo": "Pipeline(StandardScaler + LogisticRegression)",
        "hiperparametros_seleccionados": best_params,
        "umbral_seleccionado": best_th,
        "exploracion_hiperparametros_validacion": history,
        "intercambio_umbrales_validacion": th_tradeoff,
    }


def write_human_summary(eval_report: Dict[str, Any], out_path: Path) -> None:
    lines = [
        "# Resumen de Evaluación - Modelos Gimnasio v2 (Datos Sintéticos)",
        "",
        "> **Nota metodológica:** Todos los registros provienen de una simulación sintética longitudinal (`longitudinal-v2`). Estos indicadores miden la capacidad de aprendizaje sobre las reglas simuladas y no deben interpretarse como precisión validada con socios reales.",
        "",
        "## 1. Partición de Datos (Aislamiento por Cohorte y Brecha >= 60 días)",
        "",
        f"- **Brecha Train -> Validación:** {eval_report['particion']['gap_dias_train_val']} días",
        f"- **Brecha Validación -> Prueba:** {eval_report['particion']['gap_dias_val_test']} días",
        "",
        "| Partición | Socios Únicos | Filas | Período Cubierto |",
        "| :--- | ---: | ---: | :--- |",
    ]
    for p_key, p_lbl in [("train", "Entrenamiento"), ("validacion", "Validación"), ("prueba", "Prueba")]:
        info = eval_report["particion"][p_key]
        lines.append(
            f"| {p_lbl} | {info['socios_unicos']} | {info['filas']} | {info['periodo'][0]} a {info['periodo'][1]} |"
        )

    for target in ["adherencia", "abandono", "permanencia"]:
        m_info = eval_report["modelos"][target]
        lines.extend(
            [
                "",
                f"## 2. Modelo: `{target}` ({m_info['seleccion']['algoritmo']})",
                f"- **Hiperparámetros:** `{json.dumps(m_info['seleccion']['hiperparametros_seleccionados'])}`",
            ]
        )
        if "umbral_seleccionado" in m_info["seleccion"]:
            lines.append(f"- **Umbral elegido en validación:** `{m_info['seleccion']['umbral_seleccionado']}`")

        for split_name in ["entrenamiento", "validacion", "prueba"]:
            ev = m_info["metricas"][split_name]
            lines.extend(
                [
                    "",
                    f"### Partición: {split_name.capitalize()}",
                    f"- **Distribución real:** `{json.dumps(ev['distribucion_real'], ensure_ascii=False)}`",
                    f"- **Exactitud:** {ev['exactitud']:.4f} (Baseline mayoría: {ev['baseline_clase_mayoritaria']['exactitud']:.4f})",
                    f"- **F1 Macro:** {ev['f1_macro']:.4f} (Baseline mayoría: {ev['baseline_clase_mayoritaria']['f1_macro']:.4f})",
                    f"- **Matriz de confusión (`{ev['etiquetas_matriz']}`):** `{ev['matriz_confusion']}`",
                ]
            )
            if "conteo_operativo_abandono" in ev:
                op = ev["conteo_operativo_abandono"]
                lines.append(
                    f"- **Conteo operativo:** Detectados (TP) = {op['abandonos_detectados_TP']}, "
                    f"Omitidos (FN) = {op['abandonos_omitidos_FN']}, "
                    f"Falsas alertas (FP) = {op['falsas_alertas_FP']}"
                )
            if "conteo_operativo_permanencia" in ev:
                op = ev["conteo_operativo_permanencia"]
                lines.append(
                    f"- **Conteo operativo 'No cumple meta' (clase 0):** Detectados = {op['no_cumple_meta_detectados_TP_clase0']}, "
                    f"Omitidos = {op['no_cumple_meta_omitidos_FN_clase0']}, "
                    f"Falsas alertas = {op['falsas_alertas_no_cumple_FP_clase0']}"
                )

    out_path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Entrenamiento y evaluación v2 de modelos del gimnasio.")
    parser.add_argument("--dataset", type=str, default="datos_v2/dataset_ventanas_v2.csv", help="Ruta al CSV de ventanas.")
    parser.add_argument("--output-dir", type=str, default="artefactos_v2", help="Directorio de salida de modelos y reportes.")
    parser.add_argument("--seed", type=int, default=202611, help="Semilla aleatoria fija.")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(args.dataset)
    assert list(df.columns[2:13]) == FEATURE_COLUMNS, "El orden de las 11 columnas de entrada no coincide."

    train_df, val_df, test_df, split_info = split_cohort_and_time(df, seed=args.seed, gap_days=63)
    input_limits = compute_input_limits(train_df)

    X_train, X_val, X_test = (
        train_df[FEATURE_COLUMNS],
        val_df[FEATURE_COLUMNS],
        test_df[FEATURE_COLUMNS],
    )

    # 1. Entrenar Adherencia
    y_train_adh = train_df["adherencia"].to_numpy()
    y_val_adh = val_df["adherencia"].to_numpy()
    y_test_adh = test_df["adherencia"].to_numpy()

    model_adh, info_adh = train_and_select_adherencia(X_train, y_train_adh, X_val, y_val_adh, args.seed)
    metrics_adh = {
        "entrenamiento": evaluate_classification(y_train_adh, model_adh.predict(X_train), ["Alta", "Media", "Baja"], "adherencia"),
        "validacion": evaluate_classification(y_val_adh, model_adh.predict(X_val), ["Alta", "Media", "Baja"], "adherencia"),
        "prueba": evaluate_classification(y_test_adh, model_adh.predict(X_test), ["Alta", "Media", "Baja"], "adherencia"),
    }

    # 2. Entrenar Abandono
    y_train_aba = train_df["abandono"].to_numpy()
    y_val_aba = val_df["abandono"].to_numpy()
    y_test_aba = test_df["abandono"].to_numpy()

    model_aba, th_aba, info_aba = train_and_select_abandono(X_train, y_train_aba, X_val, y_val_aba, args.seed)
    metrics_aba = {
        "entrenamiento": evaluate_classification(
            y_train_aba, predict_with_threshold(model_aba, X_train, 1, th_aba), [0, 1], "abandono"
        ),
        "validacion": evaluate_classification(
            y_val_aba, predict_with_threshold(model_aba, X_val, 1, th_aba), [0, 1], "abandono"
        ),
        "prueba": evaluate_classification(
            y_test_aba, predict_with_threshold(model_aba, X_test, 1, th_aba), [0, 1], "abandono"
        ),
    }

    # 3. Entrenar Permanencia
    y_train_per = train_df["permanencia"].to_numpy()
    y_val_per = val_df["permanencia"].to_numpy()
    y_test_per = test_df["permanencia"].to_numpy()

    model_per, th_per, info_per = train_and_select_permanencia(X_train, y_train_per, X_val, y_val_per, args.seed)
    metrics_per = {
        "entrenamiento": evaluate_classification(
            y_train_per, predict_with_threshold(model_per, X_train, 1, th_per), [0, 1], "permanencia"
        ),
        "validacion": evaluate_classification(
            y_val_per, predict_with_threshold(model_per, X_val, 1, th_per), [0, 1], "permanencia"
        ),
        "prueba": evaluate_classification(
            y_test_per, predict_with_threshold(model_per, X_test, 1, th_per), [0, 1], "permanencia"
        ),
    }

    # Serializar artefactos joblib (solo estimadores/Pipeline estándar de scikit-learn)
    artifacts_spec = {
        "modelo_adherencia_v2.joblib": {
            "modelo": model_adh,
            "columnas": FEATURE_COLUMNS,
            "outcome_rule_version": "future-30-60-v1",
            "dataset_version": "longitudinal-v2",
            "metrics": metrics_adh,
            "input_limits": input_limits,
            "decision_threshold": None,
        },
        "modelo_abandono_v2.joblib": {
            "modelo": model_aba,
            "columnas": FEATURE_COLUMNS,
            "outcome_rule_version": "future-30-60-v1",
            "dataset_version": "longitudinal-v2",
            "metrics": metrics_aba,
            "input_limits": input_limits,
            "decision_threshold": float(th_aba),
        },
        "modelo_permanencia_v2.joblib": {
            "modelo": model_per,
            "columnas": FEATURE_COLUMNS,
            "outcome_rule_version": "future-30-60-v1",
            "dataset_version": "longitudinal-v2",
            "metrics": metrics_per,
            "input_limits": input_limits,
            "decision_threshold": float(th_per),
        },
    }

    manifest_files = []
    for fname, payload in artifacts_spec.items():
        fpath = out_dir / fname
        joblib.dump(payload, fpath)
        manifest_files.append(
            {
                "archivo": fname,
                "sha256": compute_sha256(fpath),
                "bytes": fpath.stat().st_size,
            }
        )

    eval_report = {
        "dataset_version": "longitudinal-v2",
        "outcome_rule_version": "future-30-60-v1",
        "entorno": {
            "scikit_learn": sklearn.__version__,
            "pandas": pd.__version__,
            "joblib": joblib.__version__,
            "seed": args.seed,
        },
        "particion": split_info,
        "modelos": {
            "adherencia": {"seleccion": info_adh, "metricas": metrics_adh},
            "abandono": {"seleccion": info_aba, "metricas": metrics_aba},
            "permanencia": {"seleccion": info_per, "metricas": metrics_per},
        },
    }

    eval_json_path = out_dir / "evaluacion_v2.json"
    with open(eval_json_path, "w", encoding="utf-8") as f:
        json.dump(eval_report, f, indent=2, ensure_ascii=False)

    resumen_md_path = out_dir / "resumen_metricas_v2.md"
    write_human_summary(eval_report, resumen_md_path)

    manifest_files.extend(
        [
            {
                "archivo": "evaluacion_v2.json",
                "sha256": compute_sha256(eval_json_path),
                "bytes": eval_json_path.stat().st_size,
            },
            {
                "archivo": "resumen_metricas_v2.md",
                "sha256": compute_sha256(resumen_md_path),
                "bytes": resumen_md_path.stat().st_size,
            },
        ]
    )

    manifest_path = out_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "dataset_version": "longitudinal-v2",
                "outcome_rule_version": "future-30-60-v1",
                "archivos": manifest_files,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    print(f"[OK] Modelos y reportes generados en: {out_dir.resolve()}")
    print(f"[OK] Resumen legible en: {resumen_md_path.resolve()}")
    print(f"[OK] Manifiesto SHA-256 en: {manifest_path.resolve()}")


if __name__ == "__main__":
    main()