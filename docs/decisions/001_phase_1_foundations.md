# ADR 001: Fundamentos de la Fase 1

## Decisiones

- Python 3.14.5 es el runtime local seleccionado. Mantiene compatibilidad con el artefacto histórico y XGBoost 3.4.1 ofrece wheels para Windows amd64 y Linux manylinux 2.28 amd64. La resolución incluye ambos entornos. Una ejecución Linux queda pendiente de la Fase 3.
- El champion se conserva como UBJ, se valida por SHA-256 antes de cargarlo y el manifiesto portable no contiene rutas privadas. No se convierte a pickle.
- El serving contiene únicamente NumPy, pandas, scikit-learn y XGBoost. MLflow, Evidently y Optuna quedan fuera hasta que un proceso de entrenamiento o monitoreo los requiera.
- Prometheus y Grafana locales podrán consultar un servicio Cloud en la demostración académica. Una operación profesional requiere un host persistente independiente. Evidently se ejecutará en lote, fuera de la ruta de scoring. El replay histórico será etiquetado como replay y no como tráfico online.
- La captura posterior de features y predicciones requerirá minimización, autorización, política de retención y exclusión de identificadores y payloads. La reutilización se demostrará después con un segundo modelo.

## Consecuencias

La interfaz actual es `FraudPredictor.predict(frame)`. El adaptador de fraude conserva features, umbral y modelo. Los helpers de artifacts viven en `app/core`. Esta separación permite incorporar otro caso sin trasladar la lógica de fraude a la infraestructura.

## Pendientes

Validar ejecución real Linux, licencia de redistribución del código/modelo, formato UBJ frente al literal `.pkl` del docente, release público y política de monitoreo Cloud.
