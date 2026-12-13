# Fraud Detection MLOps

Servicio local de inferencia para el champion XGBoost de fraude PaySim. El artefacto es inmutable y la API reutiliza exactamente el predictor, las transformaciones y el umbral verificados en la Fase 1.

[![test-and-build](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/workflows/test_and_build.yml/badge.svg?branch=main)](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/workflows/test_and_build.yml)

Repositorio público: <https://github.com/elverluiszuniga-netizen/fraud-detection-mlops>

## Integración continua y versionado

```mermaid
flowchart LR
    Push[Push o pull request] --> Checks[Ruff, Pytest y hash del champion]
    Checks --> Docker[Build y pruebas Docker Linux amd64]
    Docker --> HTTP[Readiness, HTTP y paridad]
    HTTP -->|push main o tag v*| GHCR[GHCR por SHA del commit]
    GHCR --> Pull[Pull anónimo y smoke publicado]
```

El workflow `test-and-build` se ejecuta en pull requests y pushes a `main`. Solo un push validado a `main` o una etiqueta `v*` puede publicar en GHCR. La imagen recibe una etiqueta inmutable `sha-<commit-completo>` y, para etiquetas de versión, también `v*`. Las etiquetas incluyen metadata OCI de fuente y revisión. La publicación queda después de Ruff, Pytest, hash del champion, build Linux, readiness, smoke HTTP y paridad.

Tras una ejecución verde, descargar una imagen por SHA y ejecutarla localmente:

```powershell
$commit = '<full-commit-sha>'
docker pull "ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops:sha-$commit"
docker run --rm --publish 127.0.0.1:8000:8000 "ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops:sha-$commit"
```

El paquete público y sus tags se consultan en <https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/pkgs/container/fraud-detection-mlops>.

## Inicio reproducible

Se requiere Python 3.14.5 y `uv`. Desde un entorno limpio:

```powershell
$env:UV_CACHE_DIR = "$PWD/.uv-cache"
uv sync --frozen --all-groups
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

La especificación interactiva queda disponible en `http://127.0.0.1:8000/docs` y el esquema OpenAPI en `/openapi.json`.

## Flujo de inferencia

```mermaid
flowchart LR
    Client[Cliente JSON] --> Contract[Contrato Pydantic]
    Contract --> API[FastAPI POST /predict]
    API --> Features[Feature engineering de fraude]
    Artifact[UBJ + manifest + SHA-256] --> Predictor[FraudPredictor cargado una vez]
    Features --> Predictor
    Predictor --> Response[Score, clase, umbral, versión, request ID]
    API --> Metrics[/metrics Prometheus]
```

El proceso carga una instancia del champion al importar la entrada ASGI. Esa carga valida el manifiesto, el SHA-256, los 44 árboles almacenados y el rango efectivo de 24 rondas. La API no reentrena, no persiste solicitudes y no vuelve a cargar el modelo por petición.

## Contrato `POST /predict`

Los seis campos raw son obligatorios: `step`, `amount`, `oldbalanceOrg`, `oldbalanceDest`, `nameDest` y `type`. Los números deben ser JSON numéricos finitos, no negativos y representables por la matriz `float32` del champion. No se aceptan campos extra ni cadenas numéricas. `nameDest` puede ser `null`, y `type` desconocido o `null` conserva la semántica validada `type_UNKNOWN`.

Ejemplo reproducible con valores sintéticos equivalentes al primer fixture:

```powershell
$body = @{
  step = 1; amount = 1; oldbalanceOrg = 1; oldbalanceDest = 1
  nameDest = 'C1'; type = 'PAYMENT'
} | ConvertTo-Json -Compress
Invoke-RestMethod http://127.0.0.1:8000/predict -Method Post -ContentType 'application/json' -Body $body
```

Respuesta representativa:

```json
{
  "fraud_probability": 0.0036018947139382362,
  "is_fraud": false,
  "threshold": 0.5,
  "model_version": "1.0.0-local-parity",
  "request_id": "generated-uuid"
}
```

## Endpoints y operación

| Endpoint | Uso | Resultado esperado |
|---|---|---|
| `POST /predict` | Valida y puntúa una transacción | 200, 422, 503 o 500 seguro |
| `GET /health` | Liveness del proceso | 200 incluso si el modelo no está listo |
| `GET /ready` | Readiness del champion validado | 200 o 503 |
| `GET /metrics` | Métricas Prometheus | Texto Prometheus |
| `GET /docs` | Swagger UI | 200 |

Los errores devuelven un `request_id`, sin stack traces, rutas locales ni payload de entrada. Los logs JSON incluyen solamente timestamp, nivel, ruta, método, estado, duración y ese identificador. No incluyen saldos, nombres de cuenta ni identificadores de cliente.

`/metrics` expone solicitudes y latencia por método, ruta y estado, latencia de inferencia, predicciones por clase y errores de inferencia. También registra los colectores de proceso que la plataforma soporte. En Windows, `prometheus-client` no publica todas las métricas de proceso, por lo que CPU y RSS se verificarán en Linux durante Docker.

## Validación local

```powershell
uv run ruff format --check app tests
uv run ruff check app tests
uv run pytest -q
```

La Fase 2 verificó por HTTP local `/health`, `/ready`, `/predict`, `/metrics` y `/docs`. La predicción del primer fixture fue `0.0036018947139382362`, clase `false`, y el contador `fraud_api_predictions_total{classification="false"}` cambió de ausente a `1.0`.

## Contenedor Linux amd64

La imagen usa `python:3.14.5-slim-bookworm` fijada al digest `sha256:a9bee15510a364124aa24692899d269835683b883de42f7ebec8c293cf679ccb`. El build multietapa instala las dependencias runtime desde `uv.lock`, ejecuta las pruebas en una etapa Linux separada y deja fuera de la imagen final las herramientas de build y test. `libgomp1` es la dependencia runtime explícita de OpenMP para XGBoost.

Construir la etapa que prueba el proyecto en Linux amd64:

```powershell
docker build --platform linux/amd64 --target test --tag fraud-detection-mlops:test .
```

Construir y ejecutar la imagen runtime:

```powershell
docker build --platform linux/amd64 --target runtime --tag fraud-detection-mlops:0.1.0-local .
docker run --rm --detach --name fraud-api --publish 127.0.0.1:8000:8000 fraud-detection-mlops:0.1.0-local
```

Verificar y detener el contenedor:

```powershell
Invoke-WebRequest http://127.0.0.1:8000/health
Invoke-WebRequest http://127.0.0.1:8000/ready
Invoke-WebRequest http://127.0.0.1:8000/openapi.json
docker inspect --format '{{.State.Health.Status}} {{.Config.User}}' fraud-api
docker logs fraud-api
docker stop fraud-api
```

La Fase 3 midió una imagen de 398.21 MiB, arranque hasta `/ready` de 3.182 s y latencia media host-a-contenedor de 15.826 ms sobre los siete fixtures. Estas medidas son locales con Docker Desktop Linux amd64, imagen ya construida y solicitudes secuenciales. La paridad fue exacta frente a los fixtures con tolerancia `1e-7`.

## Límites vigentes

La API no incluye CI/CD, autenticación, cuotas, almacenamiento de tráfico, Evidently, Prometheus/Grafana ni despliegue. La imagen Docker está validada en Linux amd64, pero la operación remota y la observabilidad completa corresponden a fases posteriores.
