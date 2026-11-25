# Escenario coherente de pruebas — 13/11/2026

Historial ficticio desde 01/07/2026 hasta 12/11/2026. No representa clientes reales.

Cada socio tiene días habituales, horarios, ausencias cortas y uno de cinco patrones: constante, moderado, reducción, recuperación u ocasional. Las reservas pueden terminar en asistencia, cancelación o ausencia. Una asistencia a clase requiere ingreso previo; no se exceden aforos. El uso diario incluye días con cero y sus sumas concuerdan con el agregado mensual.

La inferencia usa 30 días completos hasta ayer. Comparación de ventanas:
- Referencia 06/11: 07/10–05/11.
- Referencia 13/11: 14/10–12/11.
La variación compara con los 30 días anteriores; pagos rechazados, 90 días; reclamos, 180 días. El uso diario de app reemplaza el agregado mensual como entrada de inferencia. Debe registrarse cada día, incluido cero. No se imputan datos faltantes.

Se preservaron los registros manuales y las cuentas. Se reemplazaron los eventos identificados en los manifiestos de simulación. Los pagos anticipados se conservaron y los períodos mensuales parciales generados se prorratearon. Las fechas y datos previos están en el respaldo de backups.

Las ejecuciones antiguas quedaron archivadas; no se borran sus relaciones. Las nuevas reconstrucciones históricas conservan la fecha real de ejecución y muestran el período histórico evaluado. No se falsifican sus timestamps.

Verificación: 30 socios procesados en ambos cortes, tres modelos. Cambios de categoría: adherencia 9, permanencia 4, abandono 3. Una categoría puede mantenerse aunque cambien las entradas o el puntaje.

Este cambio de ventana es una regla operativa para el prototipo. Los modelos se entrenaron con variables mensuales simuladas; hay que validar esta nueva definición antes de presentar métricas como rendimiento real. No se modificaron los modelos para forzar diferencias.
