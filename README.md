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
    HTTP --> Security[Trivy, VEX, excepciones e inventario]
    Security -->|push validado a main o tag v*| GHCR[GHCR público por SHA]
```

El workflow `test-and-build` se ejecuta en pull requests, pushes a `main`, ejecución manual y cada lunes. Solo un push validado a `main` o una etiqueta `v*` puede publicar en GHCR. La imagen recibe una etiqueta inmutable `sha-<commit-completo>` y, para etiquetas de versión, también `v*`. Las etiquetas incluyen metadata OCI de fuente y revisión. La publicación queda después de Ruff, Pytest, hash del champion, build Linux, readiness, smoke HTTP, paridad, Trivy, VEX, excepciones temporales e inventario.

La imagen vigente se descarga anónimamente por digest o por su tag inmutable:

```powershell
$commit = '<full-commit-sha>'
docker pull "ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops:sha-$commit"
docker run --rm --publish 127.0.0.1:8000:8000 "ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops:sha-$commit"
```

El paquete es público después de una ejecución CI verde, atestación y auditoría
de todas las versiones. La cadena vulnerable previa fue retirada; no use tags
distintos de un digest o de `sha-af7fd58f3c14141361dc9953ba8393e710f1d9df` sin
revisar su workflow y su informe Trivy.

## Gate de seguridad del runtime

El runtime productivo es `debian:bookworm-slim` fijado por digest. Cada ejecución de CI y el escaneo semanal del lunes 03:17 UTC generan un informe Trivy JSON y un SBOM CycloneDX, retenidos 35 días. El gate falla ante cualquier hallazgo High/Critical salvo ocho excepciones High exactas, de riesgo bajo y hasta el 12 de enero de 2027, o el VEX exacto de zlib validado contra la ausencia de MiniZip. No hay exclusiones generales.

Los controles y su evidencia están en [security/exceptions/bookworm-minimal.json](security/exceptions/bookworm-minimal.json), [security/vex/bookworm-minimal.openvex.json](security/vex/bookworm-minimal.openvex.json) y [ADR 004](docs/decisions/004_runtime_security_evaluation.md). Si una excepción expira, aparece una vulnerabilidad nueva o cambia el inventario, la publicación queda bloqueada automáticamente.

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
| `GET /metrics` | Métricas Prometheus | Bearer token: 401 ausente, 403 inválido, 200 autorizado |
| `GET /docs` | Swagger UI | 200 |

Los errores devuelven un `request_id`, sin stack traces, rutas locales ni payload de entrada. Los logs JSON incluyen solamente timestamp, nivel, ruta, método, estado, duración y ese identificador. No incluyen saldos, nombres de cuenta ni identificadores de cliente.

`/metrics` expone solicitudes y latencia por método, ruta y estado, latencia de inferencia, predicciones por clase y errores de inferencia. Requiere `METRICS_BEARER_TOKEN`; si no se configura, devuelve 503 de forma segura. Nunca copie el valor del token en comandos, Git, logs o documentación. También registra los colectores de proceso que la plataforma soporte. En Windows, `prometheus-client` no publica todas las métricas de proceso, por lo que CPU y RSS se verificarán en Linux durante Docker.

El cuerpo HTTP se limita por defecto a 64 KiB mediante middleware ASGI. El límite cuenta cuerpos fragmentados y no confía sólo en `Content-Length`; una solicitud excesiva devuelve 413 antes de llegar al contrato de predicción.

## Despliegue Azure de Fase 5

La API está desplegada en Azure Container Apps Consumption, Brazil South:
<https://fdmlop-fraud-api.agreeablerock-d29f20a9.brazilsouth.azurecontainerapps.io>.
La infraestructura declarativa está en `infra/azure/`; el estado, los límites y
las mediciones reales están en [el informe de Fase 5](PHASE_5_IMPLEMENTATION_REPORT.md).

GitHub Actions ejecuta CD sólo después de CI exitoso en `main`: resuelve el
digest, verifica la atestación, autentica con OIDC de mínimo privilegio y prueba
la revisión. El token de métricas se mantiene en el GitHub Environment
`azure-production` y en el secreto de Container Apps. Véase la [guía de
operación](docs/operations/phase_5_azure_operations.md) para rotación y rollback.

## Validación local

```powershell
uv run ruff format --check app tests
uv run ruff check app tests
uv run pytest -q
```

La Fase 2 verificó por HTTP local `/health`, `/ready`, `/predict`, `/metrics` y `/docs`. La predicción del primer fixture fue `0.0036018947139382362`, clase `false`, y el contador `fraud_api_predictions_total{classification="false"}` cambió de ausente a `1.0`.

## Contenedor Linux amd64

La imagen usa un builder `python:3.14.5-slim-bookworm` fijado al digest `sha256:a9bee15510a364124aa24692899d269835683b883de42f7ebec8c293cf679ccb` y un runtime `debian:bookworm-slim` fijado a `sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e`. El build multietapa instala las dependencias runtime desde `uv.lock`, ejecuta las pruebas en una etapa Linux separada y deja fuera de la imagen final las herramientas de build y test. `libgomp1` conserva OpenMP para XGBoost; `libffi8`, `libssl3` y certificados CA conservan extensiones nativas y TLS.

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

La validación de seguridad de Fase 4 midió 405.30 MiB y 4.721 s hasta `/ready`, con Docker Desktop Linux amd64 y una imagen recién iniciada. Los siete fixtures conservaron paridad con tolerancia `1e-7`; además se validaron TLS con CA, healthcheck sano, usuario `appuser`, hash del champion, 24 rondas y umbral 0.5.

## Límites vigentes

La API no autentica `/predict` para conservar la evaluación académica; sólo
`/metrics` está protegido. No existe rate limiting distribuido, WAF,
almacenamiento de tráfico, Evidently, Prometheus/Grafana persistentes ni
monitoring de drift. CI/CD, GHCR y la operación cloud básica están implementados;
la observabilidad y gobernanza de datos pertenecen a Fase 6 y requieren otra
autorización.
