# ADR 002: contrato HTTP e instrumentación inicial

## Contexto

La Fase 2 necesita servir el champion sin copiar la ingeniería de variables ni cambiar su score. El contrato debe rechazar entradas incompatibles y permitir operación local sin registrar datos transaccionales.

## Decisión

- FastAPI compone la infraestructura HTTP en `app/main.py`; el contrato de PaySim reside en `app/fraud/schemas.py`.
- `FraudPredictor` se crea una vez al inicializar la entrada ASGI. Conserva la validación de manifiesto, hash y 24 rondas de Fase 1.
- Pydantic usa contrato estricto, prohíbe campos extra, rechaza no finitos y restringe valores a la matriz `float32`. Los tipos no conocidos mantienen el sentinel de negocio `type_UNKNOWN`.
- Liveness no depende del modelo. Readiness y predicción devuelven 503 cuando el predictor no está disponible.
- Logging JSON y Prometheus usan rutas y estados de baja cardinalidad. No usan payload, IP, identificadores de cliente ni request ID como etiquetas.

## Consecuencias

El contrato conserva la paridad y resulta testeable con dobles de predictor. La carga ocurre en el proceso de serving, no por solicitud. Las métricas de CPU/RSS dependen de las capacidades del sistema operativo, por lo que su comprobación de producción queda para el contenedor Linux.
