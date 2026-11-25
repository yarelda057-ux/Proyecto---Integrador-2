"""Presentation data from the exact model artifact used for inference."""


FEATURE_LABELS = {
    "edad": "Edad",
    "antiguedad_dias": "Antigüedad",
    "visitas_semana": "Visitas por semana",
    "variacion_visitas": "Variación de visitas",
    "dias_ultima_visita": "Días desde última visita",
    "pagos_rechazados_3m": "Pagos rechazados",
    "clases_reservadas_mes": "Reservas de clase",
    "uso_app_mes": "Uso de app",
    "reclamos_6m": "Reclamos",
    "genero_M": "Género M",
    "tipo_plan_Smart": "Plan Smart",
    "dias_para_vencimiento": "Días hasta vencimiento",
}


def class_label(objective, value):
    if objective == "churn":
        return "Abandona" if str(value) == "1" else "No abandona"
    if objective == "permanence":
        return "Cumple meta" if str(value) == "1" else "No cumple meta"
    return str(value)


def technical_details(bundle, objective, mapping):
    model = bundle["modelo"]
    metrics = bundle.get("metrics", {})
    if hasattr(model, "tree_"):
        algorithm = "Árbol de decisión"
        parameters = [
            ("Criterio", model.criterion),
            ("Profundidad máxima", model.max_depth),
            ("Hojas mínimas por grupo", model.min_samples_leaf),
            ("Nodos del árbol", model.tree_.node_count),
        ]
        weights = list(model.feature_importances_)
        importance_kind = "Importancia de variables del árbol"
    elif hasattr(model, "estimators_"):
        algorithm = "Bosque aleatorio (Random Forest)"
        parameters = [
            ("Árboles entrenados", len(model.estimators_)),
            ("Criterio", model.criterion),
            ("Profundidad máxima", model.max_depth),
            ("Hojas mínimas por grupo", model.min_samples_leaf),
            ("Balance de clases", model.class_weight),
        ]
        weights = list(model.feature_importances_)
        importance_kind = "Importancia de variables del bosque"
    else:
        classifier = model.named_steps["clf"]
        algorithm = "Regresión logística con variables estandarizadas"
        parameters = [
            ("Árboles usados", 0),
            ("Regularización C", classifier.C),
            ("Balance de clases", classifier.class_weight),
            ("Iteraciones máximas", classifier.max_iter),
            ("Umbral de decisión", bundle.get("decision_threshold", 0.5)),
        ]
        weights = [abs(float(value)) for value in classifier.coef_[0]]
        importance_kind = "Magnitud de coeficientes estandarizados"

    weights_ranked = sorted(zip(bundle["columnas"], weights), key=lambda item: item[1], reverse=True)[:6]
    largest = max((value for _, value in weights_ranked), default=1) or 1
    importance = [
        {"label": FEATURE_LABELS.get(name, name), "value": round(float(value), 3),
         "bar": round(float(value) / largest * 100, 1)}
        for name, value in weights_ranked
    ]
    probabilities = [
        {"label": class_label(objective, label), "value": round(mapping[str(label)] * 100, 1)}
        for label in model.classes_
    ]
    matrix = metrics.get("confusion_matrix", [])
    matrix_rows = []
    peak = max((value for row in matrix for value in row), default=1) or 1
    for label, counts in zip(metrics.get("classes", []), matrix):
        matrix_rows.append({"label": class_label(objective, label), "cells": [
            {"count": count, "heat": round(count / peak * 82 + 8)} for count in counts
        ]})
    return {
        "algorithm": algorithm, "parameters": parameters,
        "probabilities": probabilities, "importance": importance,
        "importance_kind": importance_kind,
        "accuracy": round(metrics.get("accuracy", 0) * 100, 1),
        "f1_macro": round(metrics.get("f1_macro", 0), 3),
        "train_accuracy": round(metrics.get("train_accuracy", 0) * 100, 1),
        "sample_count": metrics.get("sample_count") or sum(sum(row) for row in matrix),
        "matrix_labels": [class_label(objective, value) for value in metrics.get("classes", [])],
        "matrix_rows": matrix_rows,
    }
