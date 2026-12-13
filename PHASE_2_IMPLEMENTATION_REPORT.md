# Informe de implementación — Fase 2

**Fecha:** 12 de diciembre de 2026
**Alcance:** API REST local e instrumentación inicial. Sin Docker, CI/CD, Git ni cambios remotos.

## Entregables

- FastAPI con `POST /predict`, `GET /health`, `GET /ready`, `GET /metrics`, `/docs` y OpenAPI.
- Contrato Pydantic estricto, respuestas seguras 422, 503 y 500, y UUID por solicitud.
- Carga única del predictor por proceso, con las validaciones existentes de manifiesto, hash y metadata del champion.
- Logging JSON sin payloads ni identificadores de cliente.
- Métricas Prometheus de solicitudes, latencias, inferencias, errores y distribución de clases.
- Pruebas API de éxito, paridad completa, campos faltantes, valores inválidos, categoría desconocida, modelo no disponible, error interno seguro, health, readiness, docs y métricas.

## Evidencia verificada

| Control | Resultado |
|---|---|
| `ruff format --check app tests` | 18 archivos ya formateados |
| `ruff check app tests` | Correcto |
| `pytest -q --basetemp tmp\\pytest-phase2-validation` | 26 aprobadas en 2.33 s |
| HTTP Uvicorn en `127.0.0.1` | `/health`, `/ready`, `/docs` y `/predict`: 200 |
| Predicción HTTP del fixture 0 | score `0.0036018947139382362`, clase `false`, threshold `0.5` |
| Métricas HTTP | `fraud_api_predictions_total{classification="false"}` pasó de ausente a `1.0` |
| SHA-256 champion | `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4` |

La paridad de API compara los siete fixtures de referencia contra los scores de Fase 1 con `atol=1e-7` y las clases exactamente. No se reentrenó ni reemplazó el artefacto.

## Entorno fijado

Python 3.14.5, uv 0.11.16, FastAPI 0.168.0, Pydantic 2.14.4, HTTPX 0.29.0, Uvicorn 0.34.0, Prometheus client 0.26.0, XGBoost 3.4.1, Pytest 9.1.1 y Ruff 0.15.12. `pyproject.toml`, `uv.lock` y `requirements.txt` contienen la resolución reproducible.

## Bloqueos y preparación para Fase 3

No hay bloqueo de implementación para avanzar a Docker. Antes de una imagen Linux se debe verificar en la construcción la disponibilidad de ruedas Linux amd64 para Python 3.14.5, la carga de XGBoost/OpenMP y la misma suite de paridad. No se instaló ni modificó Docker Desktop ni WSL.
