> Actualización: se utilizan ventanas de 30 días completos y uso diario de app. Consulta ESCENARIO_COHERENTE.md; las referencias a meses calendario de esta guía describen la versión anterior.

# Predicciones y seguimiento

1. Instalar requirements.txt en el entorno que ejecuta Django.
2. Mantener avance3_ml/modelos junto a Web, como está en el repositorio.
3. Ingresar como administrador y abrir Adherencia, Permanencia o Abandono.
4. Revisar los socios elegibles y los motivos de exclusión.
5. Ejecutar. Consultar resultados, datos del corte, distribución, historial y CSV.
6. Abrir Clientes en riesgo y registrar una acción. Se vincula a la última predicción de abandono.
7. Consultar Reportes por período y exportar CSV.

## Datos requeridos
Se procesa el último mes calendario terminado. Un socio debe estar activo, registrado desde el inicio de ese mes, tener fecha de nacimiento, plan Smart/Black para el período y uso mensual de app informado (cero es válido). Solo M/F está soportado por los artefactos actuales. Las entradas fuera de los rangos del dataset se muestran como pendientes, no se inventan datos.

Las visitas se cuentan por días distintos del mes y se dividen por 4.3; variación respecto al mes previo limitada a -100/60, igual que los scripts del proyecto. Sin mes previo se usa su convención de 0 o 60. Rechazos: últimos tres meses calendario; reclamos: seis meses; reservas y app: mes evaluado.

## Historial
Se guarda modelo identificado por hash, ejecución, socio, entrada congelada, resultado y probabilidades. Al cambiar registros se crea otra versión de entrada, sin alterar predicciones anteriores. El modelo se registra automáticamente al ejecutarlo por primera vez. No se reentrena ni se ejecuta diariamente.

## Interpretación y límites
Los modelos provienen del dataset simulado de avance3_ml. Las métricas del entrenamiento no son validación con clientes reales. Adherencia proyecta la categoría aprendida; permanencia estima cumplir la meta definida en el entrenamiento; abandono estima su clase y probabilidad. Riesgo alto >=0.60, medio >=0.30.

El pago anticipado de la aplicación difiere del supuesto de cobro mensual del dataset. Debe revisarse esa variable antes de afirmar validez real del modelo. No se imputan categorías desconocidas ni se interpreta una variable como causa.

Resultados observados sigue siendo registro manual; no calcular métricas de precisión sin definir y medir las etiquetas reales del período futuro. Los reportes cuentan registros y explicitan su fecha de referencia. El cierre automático diario y reentrenamiento quedan fuera de esta versión.

