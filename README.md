# Fraud Detection MLOps

Servicio local de inferencia para el champion XGBoost de fraude PaySim. El artefacto es inmutable y la API reutiliza exactamente el predictor, las transformaciones y el umbral verificados en la Fase 1.

[![test-and-build](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/workflows/test_and_build.yml/badge.svg?branch=main)](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/workflows/test_and_build.yml)

Repositorio público: <https://github.com/elverluiszuniga-netizen/fraud-detection-mlops>

## Entrega académica — estado verificable

- Repositorio: <https://github.com/elverluiszuniga-netizen/fraud-detection-mlops>
- API HTTPS: <https://fdmlop-fraud-api.agreeablerock-d29f20a9.brazilsouth.azurecontainerapps.io/docs>
- CI/CD: <https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions>
- [Model Card](MODEL_CARD.md) y [matriz de requisitos](PROJECT_REQUIREMENTS_MATRIX.md).

El 14 de diciembre de 2026 (Lima), `/health`, `/ready`, `/docs` y
`/openapi.json` respondieron `200`; un `POST /predict` sintético respondió
`200` con score `0.8839432597160339`, clase `true` y umbral `0.5`. `/metrics`
respondió `401` sin credencial, como corresponde. El código incorpora `GET
/monitor`; su activación en Azure se realiza únicamente mediante el CD manual
por digest atestado y no se declara completa antes de su validación remota.

## Integración continua y versionado

```mermaid
flowchart LR
    Push["Push o pull request"] --> Checks["Ruff, Pytest y hash del champion"]
    Checks --> Docker["Build y pruebas Docker Linux amd64"]
    Docker --> HTTP["Readiness, HTTP y paridad"]
    HTTP --> Security["Trivy, VEX, excepciones e inventario"]
    Security -->|"push validado a main o tag v*"| GHCR["GHCR público por SHA"]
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

El runtime productivo es `debian:bookworm-slim` fijado por digest. Cada ejecución de CI y el escaneo semanal del lunes 03:17 UTC generan un informe Trivy JSON y un SBOM CycloneDX, retenidos 35 días. El gate falla ante cualquier hallazgo High/Critical salvo nueve excepciones High exactas, de riesgo bajo y hasta el 12 de enero de 2027, o el VEX exacto de zlib validado contra la ausencia de MiniZip. No hay exclusiones generales.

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
    Client["Cliente JSON"] --> Contract["Contrato Pydantic"]
    Contract --> API["FastAPI POST /predict"]
    API --> Features["Feature engineering de fraude"]
    Artifact["UBJ + manifest + SHA-256"] --> Predictor["FraudPredictor cargado una vez"]
    Features --> Predictor
    Predictor --> Response["Score, clase, umbral, versión, request ID"]
    API --> Metrics["/metrics Prometheus"]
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
| `GET /monitor` | Estado seguro de captura y estadística | 200; no retorna eventos, clientes, tokens ni reportes internos |
| `GET /docs` | Swagger UI | 200 |

Los errores devuelven un `request_id`, sin stack traces, rutas locales ni payload de entrada. Los logs JSON incluyen solamente timestamp, nivel, ruta, método, estado, duración y ese identificador. No incluyen saldos, nombres de cuenta ni identificadores de cliente.

`/metrics` expone solicitudes y latencia por método, ruta y estado, latencia de inferencia, predicciones por clase y errores de inferencia. Requiere `METRICS_BEARER_TOKEN`; si no se configura, devuelve 503 de forma segura. Nunca copie el valor del token en comandos, Git, logs o documentación. También registra los colectores de proceso que la plataforma soporte. En Windows, `prometheus-client` no publica todas las métricas de proceso, por lo que CPU y RSS se verificarán en Linux durante Docker.

El cuerpo HTTP se limita por defecto a 64 KiB mediante middleware ASGI. El límite cuenta cuerpos fragmentados y no confía sólo en `Content-Length`; una solicitud excesiva devuelve 413 antes de llegar al contrato de predicción.

## Despliegue Azure de Fase 5

La API está desplegada en Azure Container Apps Consumption, Brazil South:
<https://fdmlop-fraud-api.agreeablerock-d29f20a9.brazilsouth.azurecontainerapps.io>.
La infraestructura declarativa está en `infra/azure/`; el estado, los límites y
las mediciones reales están en [el informe de Fase 5](PHASE_5_IMPLEMENTATION_REPORT.md).

GitHub Actions deja CD como operación **manual** (`workflow_dispatch`) después
de un CI exitoso: resuelve el digest, verifica la atestación, autentica con OIDC
de mínimo privilegio y prueba la revisión. Un push no despliega Azure. El token
de métricas se mantiene en el GitHub Environment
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

La imagen usa un builder `python:3.14.5-slim-bookworm` fijado al digest `sha256:a9bee15510a364124aa24692899d269835683b883de42f7ebec8c293cf679ccb` y un runtime `debian:bookworm-slim` fijado a `sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c`. El build multietapa instala las dependencias runtime desde `uv.lock`, ejecuta las pruebas en una etapa Linux separada y deja fuera de la imagen final las herramientas de build y test. `libgomp1` conserva OpenMP para XGBoost; `libffi8`, `libssl3` y certificados CA conservan extensiones nativas y TLS. La API candidata y el Monitoring Job tienen excepciones **separadas**, temporales y ligadas a su propio inventario para `CVE-2026-91094` en `dpkg 1.21.23`, con vencimiento 2027-01-12; ninguna cubre otros artefactos.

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

## Fase 6: captura durable y monitoreo local

```mermaid
flowchart LR
    Client["Cliente"] --> AzureAPI["FastAPI en ACA Express"]
    AzureAPI --> Metrics["/metrics protegido"]
    Metrics --> LocalProm["Prometheus local"]
    LocalProm --> LocalGrafana["Grafana local"]
    AzureAPI -. "evento minimizado, pendiente" .-> Queue["Azure Queue"]
    Queue -. "Job no continuo" .-> Evidently["Evidently + Blob"]
```

El diagrama separa la evidencia local validada de la arquitectura continua aún
pendiente: Prometheus y Grafana fueron ejecutados localmente; el Job de Azure no
se presenta como activo.

La API puede publicar un evento minimizado `monitoring-event/v1` después de una
predicción exitosa cuando se configura `MONITORING_QUEUE_URL`. El evento no
incluye `nameDest`, payloads ni identificadores de cuenta. Incluye únicamente
features permitidas, score, clase, umbral fijo 0.5, SHA del champion, digest de
despliegue, UUID técnico y timestamp UTC. Si Storage no confirma la cola dentro
del timeout, la respuesta de inferencia se conserva: la métrica
`fraud_api_monitoring_capture_events_total{outcome="failed"}` registra la
pérdida de observabilidad. Esto es *best effort* del productor; no es una
garantía de cero pérdidas.

El consumidor independiente usa entrega *at-least-once*: persiste primero un
Blob con ruta determinista por `event_id` y sólo después elimina el mensaje. Un
Blob ya existente equivale a duplicado seguro; una interrupción entre ambos
pasos puede repetir el mensaje, nunca se declara *exactly-once*. Eventos que no
cumplen el allowlist se ponen en cuarentena sin retener su payload. Los reportes
separan `insufficient_data`, `normal`, `warning` y `critical`; no calculan
calidad predictiva hasta disponer de etiquetas reales maduras.

### Prometheus y Grafana reproducibles

El stack local es un entregable funcional de aprendizaje; no mantiene el
monitoreo cloud 24/7 y sus puertos sólo se enlazan a `127.0.0.1`. Requiere Docker
Desktop Linux y secretos locales no versionados:

```powershell
New-Item -ItemType Directory monitoring/secrets -Force
[guid]::NewGuid().ToString('N') | Set-Content monitoring/secrets/metrics_token.txt -NoNewline
[guid]::NewGuid().ToString('N') | Set-Content monitoring/secrets/grafana_admin_password.txt -NoNewline
$env:METRICS_TOKEN_FILE = (Resolve-Path monitoring/secrets/metrics_token.txt).Path
$env:GRAFANA_ADMIN_PASSWORD_FILE = (Resolve-Path monitoring/secrets/grafana_admin_password.txt).Path
docker compose --project-directory monitoring -f monitoring/compose.yaml up --build -d
```

Prometheus usa el archivo secreto como Bearer token, conserva TSDB en volumen y
Grafana provisiona datasource y dashboard declarativamente. Verifique el
scrape sin revelar el token y detenga el stack:

```powershell
Invoke-RestMethod http://127.0.0.1:9090/api/v1/targets
Invoke-RestMethod http://127.0.0.1:3000/api/health
docker compose --project-directory monitoring -f monitoring/compose.yaml down
```

La imagen `monitoring-runtime` contiene Evidently y Blob Storage; la imagen
`runtime` de inferencia no. Antes de publicar ambas, CI construye Linux amd64,
ejecuta Ruff/Pytest, Trivy, SBOM, VEX, atestación y validación de digest. Las
excepciones de seguridad son por artefacto: una imagen del Job no hereda la
aceptación de la API.

La fundación cloud de Fase 6 se aplica antes de publicar o actualizar cargas de
trabajo mediante `infra/azure/monitoring_foundation.bicep`: crea identidades
separadas, Storage Queue, Blob y RBAC de datos mínimo. El workflow de Azure no
se activa por un `push`; exige `workflow_dispatch` con el SHA ya validado. Así
la publicación no puede actualizar la API antes de que Queue y permisos estén
disponibles. Storage requiere Entra ID y deshabilita acceso anónimo y Shared
Key, pero usa endpoint público autenticado: no se presenta como red privada.

El Job de monitoreo se crea inicialmente con `scheduleEnabled=false`: se
ejecuta una vez de manera controlada, y su propia identidad administrada guarda
de forma idempotente `baseline.parquet` y `manifest.json` en Blob. Esto evita
claves de Storage y permisos de datos para una persona. Sólo tras validar Queue
→ Blob → Evidently se aplica el mismo Bicep con `scheduleEnabled=true`, que
activa el cron diario `02:00 UTC`.

El procedimiento reproducible para aislar un fallo de red de Docker Desktop,
sin modificar DNS, proxy o firewall globales, está en la [guía operativa de
Fase 6](docs/operations/phase_6_docker_desktop_recovery.md). La evidencia de
seguridad, sus ocho excepciones individuales hasta 2027-01-12 y el VEX de
MiniZip se documentan en [la revalidación de seguridad](docs/security/phase_6_security_revalidation.md).

### Evidencia local de observabilidad

La demostración académica se ejecutó localmente el 14 de diciembre de 2026 con
tráfico sintético, no con datos de producción. Prometheus mostró el target
`fraud-api-local` en estado `UP` y el scrape autenticado de `api:8000/metrics`;
véase [captura real](docs/evidence/phase6_prometheus_target_local.png). Tras
25 `POST /predict` sintéticos, Prometheus devolvió 29 solicitudes acumuladas,
p95 HTTP de `0.00475 s`, RSS de `193,388,544 bytes` y tasa CPU de `0.00715`
segundos/segundo. Docker observó API `158.3 MiB`, Prometheus `37.34 MiB` y
Grafana `462.7 MiB`; Grafana 13.3.2 respondió `database: ok`
([captura](docs/evidence/phase6_grafana_health_local.png)).

Evidently 0.7.23 y las reglas estadísticas se validaron localmente con
baseline versionado y replay identificado. El [reporte HTML](docs/evidence/phase6_evidently_local.html)
y su [captura](docs/evidence/phase6_evidently_local.png) corresponden a un
desplazamiento sintético controlado, no a producción. El monitoreo estadístico
continuo en Azure permanece pendiente: la API principal está en ACA Express,
que no admite Container Apps Jobs. No se presenta el Job ni
Prometheus/Grafana permanentes como evidencia de producción.

## Límites vigentes

La API no autentica `/predict` para conservar la evaluación académica; sólo
`/metrics` está protegido. No existe rate limiting distribuido ni WAF. Azure
Monitor completa métricas de plataforma; las alertas administradas y el
alojamiento cloud permanente de Prometheus/Grafana requieren decisión posterior
de coste. Consulte [la propuesta de Fase 6](PHASE_6_ARCHITECTURE_PROPOSAL.md)
para alternativas, límites y metodología.
