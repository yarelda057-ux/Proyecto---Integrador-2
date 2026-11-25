# Validación de predicciones para la demostración

Fecha: 24/11/2026. Todos los datos son simulados.

## Modelos activos

| Objetivo | Artefacto activo | Motivo de selección |
|---|---|---|
| Adherencia (alta, media, baja a 30 días) | `longitudinal-demo-v3` · árbol de decisión | Mejor exactitud y F1 macro que v2 en los cortes históricos del gimnasio. |
| Abandono (a 30 días) | `longitudinal-demo-v4` · Random Forest | Añade los días hasta el vencimiento pagado, dato disponible al corte. Detecta más abandonos observados con menos falsas alertas que v3. |
| Permanencia (meta a 60 días) | `longitudinal-v2` · regresión logística | Detecta muchos más casos de «No cumple meta» que el modelo anterior. |

Los modelos `demo-v3` y `demo-v4` se entrenaron con scikit-learn 1.7.2. Conservan las reglas futuras y una separación temporal entre entrenamiento, validación y prueba. En v4, los días hasta vencimiento se calculan con una membresía ya pagada al corte; no utiliza una renovación futura. No se usó el período de prueba para seleccionar hiperparámetros dentro de cada entrenamiento.

## Comparación con resultados observados

Se evaluaron las predicciones de los cortes 06/09, 13/09 y 20/09/2026. Son 678 predicciones por objetivo; un socio puede aparecer en más de un corte. Para cada corte se reconstruyeron las variables usando solo registros hasta esa fecha y se comparó con el resultado que el sistema observó posteriormente.

| Objetivo y medida | `demo-v3` | `v2` |
|---|---:|---:|
| Adherencia · exactitud | **66,1 %** | 54,6 % |
| Adherencia · F1 macro | **0,711** | 0,514 |
| Abandono · casos detectados de 108 observados | **59 con v4** | 31 con v3 · 0 con v2 |
| Abandono · falsas alertas | **54 con v4** | 58 con v3 |
| Abandono · F1 macro | **0,722 con v4** | 0,599 con v3 · 0,457 con v2 |
| Permanencia · «No cumple meta» detectados de 222 | 11 | **132** |
| Permanencia · F1 macro | 0,447 | **0,684** |

La exactitud global de abandono no basta para valorar el modelo: v2 alcanzó 84,1 % al predecir «No abandona» para todos los casos, incluidos los 108 abandonos observados. Con v4 y umbral 0,50 se detectaron 59 de 108 (54,6 %) y hubo 54 falsas alertas. Es una mejora real frente a v3, pero **todavía no alcanza la meta de detección ≥85 %**.

Se probó un umbral más bajo, 0,25, elegido para aumentar sensibilidad. En la prueba temporal interna detectó 104 de 112 abandonos (92,9 %), pero produjo 420 falsas alertas; en los cortes históricos del gimnasio produjo 431 falsas alertas para 107 detecciones. Por esa carga operativa no se activó como alerta principal. El umbral 0,50 conserva un equilibrio más útil para la demostración.

## Corte de demostración con 500 socios

Corte semanal: 22/11/2026. Los 500 socios tenían datos de entrada completos. Las tres ejecuciones terminaron y las versiones previas de ese corte se conservaron archivadas.

| Resultado | Cantidad |
|---|---:|
| Adherencia alta / media / baja | 91 / 206 / 203 |
| Abandona / No abandona | 67 / 433 |
| Cumple / No cumple meta de permanencia | 323 / 177 |

Dos ejemplos ficticios del mismo corte ilustran la coherencia de las salidas:

- Perfil de riesgo: 0,5 visitas por semana en la ventana reciente, 16 días desde su último ingreso y una membresía pagada vencida hace 6 días. Se predice adherencia baja, abandono y que no cumplirá la meta de permanencia.
- Perfil constante: 4,7 visitas por semana, último ingreso el día del corte, membresía con 29 días de vigencia restantes y 13 usos de app. Se predice adherencia alta, que no abandonará y que cumplirá la meta.

Estos ejemplos muestran coherencia entre variables y resultados; no prueban por sí mismos que se acertará en el futuro. El período futuro del corte 22/11 aún no termina, por lo que sus aciertos siguen pendientes de comprobar.

## Alcance de la evidencia

Los modelos y los registros del gimnasio son simulados. La cohorte histórica del gimnasio ya se utilizó para seleccionar el modelo activo por objetivo, por lo que no debe presentarse como prueba final independiente. En `demo-v3`, la exactitud de entrenamiento frente a la prueba temporal fue 66,3 % frente a 62,9 % en adherencia; en `demo-v4` fue aproximadamente 90,0 % frente a 88,5 % en abandono. Estas brechas no muestran una señal grande de sobreajuste en esos experimentos, pero no garantizan generalización a clientes reales. La próxima evaluación requiere una cohorte simulada nueva, sin usarla para ajustar modelos ni umbrales.

La meta OE1 se cumplió para los 500 socios elegibles del corte. La meta OE2 de aumentar la permanencia promedio en 60 % requiere una línea base y resultados observados tras acciones de retención; una predicción de permanencia no demuestra ese aumento. OE4 sigue pendiente con el umbral operativo activo.
