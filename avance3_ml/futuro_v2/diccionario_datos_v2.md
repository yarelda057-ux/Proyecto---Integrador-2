# Diccionario de Datos y Parámetros del Simulador v2

## 1. Parámetros de Ejecución del Simulador (`generar_dataset_v2.py`)
- **Versión del dataset:** `longitudinal-v2`
- **Versión de reglas objetivo:** `future-30-60-v1`
- **Semilla aleatoria (`--seed`):** `202611`
- **Socios sintéticos simulados (`--n-socios`):** `1600` (identificadores `GYM2-00001` a `GYM2-01600`, independientes de la base previa de 550 socios).
- **Período de simulación:** `2023-01-01` a `2026-10-31` (cortes dominicales válidos hasta `2026-08-30` para garantizar ventana futura completa de 60 días).
- **Duraciones de membresía simuladas:** 1 mes (58%), 3 meses (20%), 2 meses (14%), 6 meses (8%).
- **Perfiles latentes de comportamiento:** 8 arquetipos (`constante_moderado` 22%, `atleta_constante` 16%, `entusiasta_en_declive` 15%, `ocasional_irregular` 15%, `recuperacion_progresiva` 9%, `reservador_clases` 9%, `pagador_fantasma` 8%, `nunca_asiste` 6%), incluyendo pausas temporales (32%) y caídas abruptas (12%). Ningún perfil entra como variable al modelo.

---

## 2. Diccionario de Columnas (`dataset_ventanas_v2.csv`)

| Orden / Rol | Nombre de Columna | Tipo | Fórmula y Regla de Negocio |
| :--- | :--- | :--- | :--- |
| Metadato 1 | `socio_simulado_id` | `string` | Identificador único del socio (`GYM2-XXXXX`). Solo auditoría; excluido del modelo. |
| Metadato 2 | `fecha_corte` | `date` | Domingo de corte (`YYYY-MM-DD`). Requiere inscripción `<= corte - 29 días` y socio activo sin baja previa. |
| Entrada 01 | `edad` | `int` | Años cumplidos a la `fecha_corte`, acotado al rango `[14, 75]`. |
| Entrada 02 | `antiguedad_dias` | `int` | Días transcurridos entre `fecha_inscripcion` y `fecha_corte` (`>= 29`). |
| Entrada 03 | `visitas_semana` | `float` | Días distintos con ingreso en `[corte - 29, corte]` dividido entre `4.3` y redondeado a 1 decimal. |
| Entrada 04 | `variacion_visitas` | `int` | Cambio porcentual redondeado de días distintos con ingreso entre `[corte - 29, corte]` vs `[corte - 59, corte - 30]`, limitado a `[-100, 60]`. Si el período anterior tuvo `0` visitas, vale `60` si el actual `> 0` y `0` si el actual `= 0`. |
| Entrada 05 | `dias_ultima_visita` | `int` | Días entre `fecha_corte` y el último ingreso `<= corte`. Si nunca asistió, igual a `antiguedad_dias`. |
| Entrada 06 | `pagos_rechazados_3m` | `int` | Cantidad de pagos con estado `rechazado` en `[corte - 89, corte]`. |
| Entrada 07 | `clases_reservadas_mes` | `int` | Reservas de clases con estado distinto de `cancelada` en `[corte - 29, corte]`. |
| Entrada 08 | `uso_app_mes` | `int` | Suma de usos diarios de la app en `[corte - 29, corte]` (con registro diario continuo, incluyendo `0`). |
| Entrada 09 | `reclamos_6m` | `int` | Cantidad de reclamos registrados en `[corte - 179, corte]`. |
| Entrada 10 | `genero_M` | `int` | `1` si el género es `M`, `0` si es `F`. |
| Entrada 11 | `tipo_plan_Smart` | `int` | `1` si el último plan pagado registrado hasta `fecha_corte` es `Smart`, `0` si es `Black` (ignora membresías pendientes o canceladas). |
| Objetivo 1 | `adherencia` | `string` | Días distintos con ingreso en `[corte + 1, corte + 30]`: `"Alta"` (`>= 15`), `"Media"` (`7 a 14`), `"Baja"` (`0 a 6`). |
| Objetivo 2 | `abandono` | `int` | Ventana `[corte + 1, corte + 30]`: `1` si existe baja definitiva en la ventana o si al día `corte + 30` no hay membresía pagada vigente y pasaron `> 7` días desde el fin de la última cobertura pagada; `0` en caso contrario. |
| Objetivo 3 | `permanencia` | `int` | Ventana `[corte + 1, corte + 60]`: `1` solo si no hay baja definitiva, existe membresía pagada vigente al día `corte + 60` y ningún intervalo continuo sin cobertura pagada (incluyendo arrastre previo al corte) supera `7` días; `0` en los demás casos. |

---

## 3. Tablas del Historial Auditable (`datos_v2/historial_auditable/`)
1. `socios.csv`: `socio_simulado_id`, `nombre_ficticio`, `genero`, `fecha_nacimiento`, `fecha_inscripcion`, `perfil_latente_auditoria`.
2. `membresias.csv`: `membresia_id`, `socio_simulado_id`, `plan`, `duracion_meses`, `fecha_registro`, `fecha_inicio`, `fecha_fin`, `estado` (`pagada`, `cancelada_por_fallo_pago`).
3. `pagos.csv`: `pago_id`, `membresia_id`, `socio_simulado_id`, `fecha_pago`, `monto`, `estado_pago` (`aprobado`, `rechazado`).
4. `ingresos.csv`: `ingreso_id`, `socio_simulado_id`, `membresia_id`, `fecha`, `hora` (solo dentro de membresías pagadas vigentes y antes de cualquier baja definitiva).
5. `clases_sesiones.csv`: `sesion_id`, `fecha`, `disciplina`, `hora`, `aforo_maximo`, `cupos_ocupados`.
6. `reservas_clases.csv`: `reserva_id`, `sesion_id`, `socio_simulado_id`, `fecha_sesion`, `estado` (`asistida`, `no_asistio`, `cancelada`).
7. `uso_app.csv`: `socio_simulado_id`, `fecha`, `cantidad_usos` (registro diario continuo).
8. `reclamos.csv`: `reclamo_id`, `socio_simulado_id`, `fecha_reclamo`, `categoria`.
9. `bajas_definitivas.csv`: `baja_id`, `socio_simulado_id`, `fecha_baja`, `motivo`.