# Resumen de Evaluación - Modelos Gimnasio v2 (Datos Sintéticos)

> **Nota metodológica:** Todos los registros provienen de una simulación sintética longitudinal (`longitudinal-v2`). Estos indicadores miden la capacidad de aprendizaje sobre las reglas simuladas y no deben interpretarse como precisión validada con socios reales.

## 1. Partición de Datos (Aislamiento por Cohorte y Brecha >= 60 días)

- **Brecha Train -> Validación:** 70 días
- **Brecha Validación -> Prueba:** 63 días

| Partición | Socios Únicos | Filas | Período Cubierto |
| :--- | ---: | ---: | :--- |
| Entrenamiento | 902 | 43269 | 2023-02-05 a 2025-04-20 |
| Validación | 286 | 7607 | 2025-06-29 a 2026-01-18 |
| Prueba | 314 | 5504 | 2026-03-22 a 2026-08-30 |

## 2. Modelo: `adherencia` (DecisionTreeClassifier)
- **Hiperparámetros:** `{"criterion": "gini", "max_depth": 5, "min_samples_leaf": 20}`

### Partición: Entrenamiento
- **Distribución real:** `{"Alta": 7428, "Media": 17714, "Baja": 18127}`
- **Exactitud:** 0.7816 (Baseline mayoría: 0.4189)
- **F1 Macro:** 0.7642 (Baseline mayoría: 0.1968)
- **Matriz de confusión (`['Alta', 'Media', 'Baja']`):** `[[4719, 2684, 25], [1358, 14544, 1812], [149, 3424, 14554]]`

### Partición: Validacion
- **Distribución real:** `{"Alta": 1727, "Media": 3165, "Baja": 2715}`
- **Exactitud:** 0.8012 (Baseline mayoría: 0.4161)
- **F1 Macro:** 0.7924 (Baseline mayoría: 0.1959)
- **Matriz de confusión (`['Alta', 'Media', 'Baja']`):** `[[1157, 559, 11], [310, 2671, 184], [34, 414, 2267]]`

### Partición: Prueba
- **Distribución real:** `{"Alta": 900, "Media": 2124, "Baja": 2480}`
- **Exactitud:** 0.7522 (Baseline mayoría: 0.4506)
- **F1 Macro:** 0.7324 (Baseline mayoría: 0.2071)
- **Matriz de confusión (`['Alta', 'Media', 'Baja']`):** `[[545, 352, 3], [188, 1681, 255], [20, 546, 1914]]`

## 2. Modelo: `abandono` (RandomForestClassifier)
- **Hiperparámetros:** `{"n_estimators": 200, "max_depth": 8, "class_weight": null}`
- **Umbral elegido en validación:** `0.3`

### Partición: Entrenamiento
- **Distribución real:** `{"0": 37544, "1": 5725}`
- **Exactitud:** 0.9034 (Baseline mayoría: 0.8677)
- **F1 Macro:** 0.7383 (Baseline mayoría: 0.4646)
- **Matriz de confusión (`['0', '1']`):** `[[36731, 813], [3365, 2360]]`
- **Conteo operativo:** Detectados (TP) = 2360, Omitidos (FN) = 3365, Falsas alertas (FP) = 813

### Partición: Validacion
- **Distribución real:** `{"0": 6308, "1": 1299}`
- **Exactitud:** 0.9309 (Baseline mayoría: 0.8292)
- **F1 Macro:** 0.8611 (Baseline mayoría: 0.4533)
- **Matriz de confusión (`['0', '1']`):** `[[6236, 72], [454, 845]]`
- **Conteo operativo:** Detectados (TP) = 845, Omitidos (FN) = 454, Falsas alertas (FP) = 72

### Partición: Prueba
- **Distribución real:** `{"0": 4883, "1": 621}`
- **Exactitud:** 0.9079 (Baseline mayoría: 0.8872)
- **F1 Macro:** 0.7173 (Baseline mayoría: 0.4701)
- **Matriz de confusión (`['0', '1']`):** `[[4758, 125], [382, 239]]`
- **Conteo operativo:** Detectados (TP) = 239, Omitidos (FN) = 382, Falsas alertas (FP) = 125

## 2. Modelo: `permanencia` (Pipeline(StandardScaler + LogisticRegression))
- **Hiperparámetros:** `{"C": 0.5, "class_weight": "balanced", "max_iter": 1000}`
- **Umbral elegido en validación:** `0.4`

### Partición: Entrenamiento
- **Distribución real:** `{"0": 14196, "1": 29073}`
- **Exactitud:** 0.7515 (Baseline mayoría: 0.6719)
- **F1 Macro:** 0.7014 (Baseline mayoría: 0.4019)
- **Matriz de confusión (`['0', '1']`):** `[[7397, 6799], [3953, 25120]]`
- **Conteo operativo 'No cumple meta' (clase 0):** Detectados = 7397, Omitidos = 6799, Falsas alertas = 3953

### Partición: Validacion
- **Distribución real:** `{"0": 2386, "1": 5221}`
- **Exactitud:** 0.8066 (Baseline mayoría: 0.6863)
- **F1 Macro:** 0.7545 (Baseline mayoría: 0.4070)
- **Matriz de confusión (`['0', '1']`):** `[[1316, 1070], [401, 4820]]`
- **Conteo operativo 'No cumple meta' (clase 0):** Detectados = 1316, Omitidos = 1070, Falsas alertas = 401

### Partición: Prueba
- **Distribución real:** `{"0": 1678, "1": 3826}`
- **Exactitud:** 0.7309 (Baseline mayoría: 0.6951)
- **F1 Macro:** 0.6726 (Baseline mayoría: 0.4101)
- **Matriz de confusión (`['0', '1']`):** `[[850, 828], [653, 3173]]`
- **Conteo operativo 'No cumple meta' (clase 0):** Detectados = 850, Omitidos = 828, Falsas alertas = 653