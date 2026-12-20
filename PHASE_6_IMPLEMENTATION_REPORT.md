# Fase 6 — Informe de implementación y gates locales

Fecha de control: 14 de diciembre de 2026 (America/Lima). La fase permanece
abierta: las imágenes se publicaron y superaron los gates, pero la arquitectura
actual bloquea la creación del Job remoto. No se actualizó la API ni se activó
una programación.

Actualización de despliegue controlado: la fundación remota fue autorizada y
creada en `rg-fdmlop-prod-brs`, Brazil South. Incluye la cuenta Standard LRS
`fdmlopmonsxu7vlcttejf4`, Queue `monitoring-events`, contenedores privados,
lifecycle 30/180 días y dos managed identities con cuatro roles de datos
mínimos. No modificó la API existente. Storage usa TLS 1.2, cifrado en reposo,
Shared Key y acceso anónimo deshabilitados. Su red pública está habilitada para
endpoints Azure autenticados; no se declara como aislamiento privado.

## Entregables locales

- Productor API de `monitoring-event/v1` con allowlist, sin `nameDest`, cuentas
  ni payload completo. Una caída de Queue no modifica el contrato de inferencia.
- Consumidor Job con Queue→Blob *at-least-once*: persiste antes de confirmar el
  mensaje, deduplica mediante ruta por `event_id` y pone inválidos en cuarentena
  sin conservar su payload.
- Baseline compacto reproducible: 25,000 filas, semilla 42, corte histórico y
  hash `6c5cbfe36c49c6128b3d3d761efb33e2d5b63447b642169301852f929e5805a5`.
- Estadística separada de Evidently: KS, PSI, Wasserstein/IQR, chi-cuadrado,
  TV, Jensen-Shannon, Holm y reglas de calidad. Evidently genera reporte, no
  decide alertas ni entra en la imagen de inferencia.
- Bicep y Compose reutilizables, identidades separadas y puertos locales para
  Prometheus/Grafana. No se aplicó infraestructura.

## Evidencia ejecutada

| Gate | Resultado real |
| --- | --- |
| Pytest Linux amd64 | **55 passed**, 2 advertencias deprecadas de NumPy desde Evidently, 12.67 s en el build local final. |
| Ruff format/check | Correcto en `app`, `monitoring` y `tests`. |
| Paridad | Los siete fixtures de referencia preservan scores con `atol=1e-7`, clasificación y contrato. |
| Champion | SHA-256 `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4`; 24 rondas efectivas, umbral 0.5. |
| Durabilidad | Cinco pruebas: persistir antes de delete, duplicado idempotente, cuarentena minimizada, fallo Blob sin ack y publicación idempotente de la evidencia del baseline por la identidad del Job. |
| Evidently | Ejecución real en Job Linux: reporte generado con `evidently==0.7.23`. |
| Seguridad | CI `49352708851`: Trivy, SBOM, VEX, inventario, excepción individual y reescaneo posterior a publicación correctos para ambos artefactos. |
| Contenedor | Linux amd64, API y Job con `uid=10001`; imagen API 433,451,279 bytes y Job 588,103,650 bytes. |

## Incidente Docker Desktop

Durante un build previo, BuildKit devolvió `lookup http.docker.internal on
192.168.65.7:53: i/o timeout`. El diagnóstico posterior demostró resolución
Windows, HTTPS a Docker Hub, WSL2, DNS dentro de un contenedor y pull de
`hello-world`; `docker info` confirmó Linux amd64 y el proxy interno
`http.docker.internal:3128`. Dos builds posteriores con `--pull` terminaron.
La evidencia localiza la incidencia en la resolución transitoria del proxy
interno de Docker Desktop, no en DNS de Windows, WSL2 ni Docker Hub. No se
cambió DNS, proxy, firewall ni configuración global. El procedimiento seguro
está en `docs/operations/phase_6_docker_desktop_recovery.md`.

## Publicación y bloqueo de despliegue del Job

El commit `29336ab0513d3cc86a677b28e2b6261936265adf` publicó y atestó:

- API: `sha256:be5ffc7b2e2ffe8881e6a634d2f20c486120b710c5f8f6e748e45b8d9efa7ad1`.
- Monitoring Job: `sha256:511f15992d360b0c61f31eb0fdc0f6e3a48b98ca30030f614765ca498bffabf5`.

`gh attestation verify` pasó independientemente para ambos digests y el CI
terminó con éxito. El `what-if` no mostró reemplazos ni eliminaciones. Sin
embargo, la creación manual autorizada `phase6-monitoring-job-manual` terminó
en `Failed` a las 18:06:50 UTC con
`ExpressEnvironmentResourceNotSupported`: el entorno
`fdmlop-aca-env` es Express y Azure no admite `Microsoft.App/jobs` allí. La
consulta posterior confirmó que `fdmlop-monitoring-job` no existe; por tanto
tampoco se creó su asignación RBAC dependiente. La API Fase 5 no fue modificada
ni recibió identidad/configuración de Queue, y no existe cron activo.

La evidencia del baseline quedó implementada para que la identidad del Job la
suba de modo idempotente al primer run; no se concedió acceso humano al plano de
datos ni se usaron claves/SAS. Falta autorización para escoger una alternativa
material: crear un entorno ACA estándar adicional compatible con Jobs, o usar
otro ejecutor programado. No se debe asumir esa creación ni su coste.

## Riesgos pendientes y punto de autorización

### Addendum: remediación local de Bookworm (19 de diciembre de 2026)

El digest de runtime se actualizó localmente a `8fc23199…9fe2c`. La imagen
corregida del Monitoring Job (`sha256:0c8256…ac36`) pasó los controles de
integridad, non-root, VEX zlib y evaluación local de ventana insuficiente
(0.113 s, 245,820 KiB RSS). Se reutilizaron las 66 pruebas Linux ya aprobadas
para la misma fuente y `uv.lock`; no hubo publicación ni despliegue.

Trivy actualizado eliminó `CVE-2026-150246` de `login` y `passwd`, coherente
con el estado `fixed` de Bookworm en el Security Tracker de Debian. Persiste
`CVE-2026-91094` en `dpkg 1.21.23`, sin corrección disponible para Bookworm.
No puede retirarse mediante APT sin romper dependencias esenciales; el Job no
ejecuta `dpkg-source`, procesa eventos JSON y opera non-root. Se autorizó una
excepción individual de riesgo bajo sólo para el Monitoring Job, hasta
2027-01-12, revocable ante corrección Bookworm, cambio de paquete o nueva ruta
de procesamiento de paquetes. La API no está cubierta.

Los ocho High de Bookworm mantienen excepciones individuales de riesgo bajo
hasta 2027-01-12; el Critical de zlib está cubierto sólo por VEX verificable.
Los ocho High de Bookworm conservan las excepciones individuales vigentes hasta
2027-01-12 y el Critical de zlib está cubierto sólo por VEX verificable. La
publicación y sus atestaciones ya son reales, pero el Job y la evidencia Azure
Queue→Blob→Evidently siguen bloqueados por la incompatibilidad del entorno
Express. El siguiente paso requiere una decisión explícita de arquitectura y
coste; Fase 6 no está cerrada.

## Addendum: publicación y validación controlada del Job (19 de diciembre de 2026)

La afirmación histórica sobre el bloqueo Express ya no describe el estado
actual. El Job se alojó posteriormente en el entorno ACA estándar
`fdmlop-aca-monitoring-env`; la API permanece en su entorno y revisión
anteriores. El commit `8faab01360dfdf6421541aa418903ad93876b6d4` separó los
dos CDs: `test-and-build` sólo publica el Job y `deploy-monitoring-job` sólo
actualiza ese Job mediante OIDC, SHA explícito y digest inmutable.

| Control | Evidencia real |
| --- | --- |
| CI y publicación | [run 50491682988](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/runs/50491682988) correcto: Ruff, 66 pruebas Linux, hash/paridad, Trivy, SBOM, VEX, política e informe completo. |
| Artefacto promovido | Índice OCI `sha256:85ddd48ebf37c3dfcbf3950725c7ec73956a4502a10653507d6a0e3f1ccfc4b9`; manifiesto `linux/amd64` `sha256:d3ad2b8db08c5f0dac5e6f8d1ae29af73a4f561ffe28f21ad89f6853b1d350cd`. |
| Procedencia | `gh attestation verify` pasó sobre el índice OCI y el SHA fuente. |
| Despliegue aislado | [run 50492826961](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/runs/50492826961) correcto en 49 s. Sólo cambió `fdmlop-monitoring-job`, que quedó `Manual`, `0.5` vCPU y `1Gi`; la API no cambió. |
| Ejecución Azure | `fdmlop-monitoring-job-84yax42`: `Succeeded`, 13:26:41–13:27:40 UTC (59 s). Baseline: 2 objetos cargados idempotentemente. Procesamiento: 0 recibidos, 0 persistidos, 0 duplicados y 0 inválidos. Evidently: `not_run`, decisión `insufficient_data`. |

La ejecución fue una validación real de inicio, autenticación de managed
identity, carga de baseline y manejo de ventana vacía. **No** es evidencia de
Queue→Blob, idempotencia de eventos ni drift: no había eventos en la cola y la
identidad humana no tiene permisos de plano de datos (la lista de blobs fue
denegada por RBAC, como está diseñado). Para demostrar ese tramo se necesita
primero autorizar el despliegue de la captura de la API o un productor de prueba
con privilegio de Queue estrictamente acotado; no se debe usar Shared Key ni
otorgar acceso humano amplio.

El inventario canónico del Job promovido es
`722c38271aa707a70790bbfbc95fda5d62f6cdf89b1be1e5d2a311732c6e0075`
(92 paquetes). El champion mantiene SHA-256
`44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4`, 24
rondas y umbral 0.5. La excepción nueva queda limitada a `dpkg 1.21.23`,
`CVE-2026-91094`, este Job y el 2027-01-12. Cost Management aún devolvió
coste `None`/sin moneda para el periodo consultado; se registran los 59 s de
ejecución y se debe revisar el portal tras la latencia normal de facturación.

La Fase 6 sigue abierta. Pendientes: actualizar la API por un CD independiente
sin extender esta excepción, desplegar `/monitor` y la captura minimizada,
autorizar un productor de prueba, probar Queue→Blob/Evidently con eventos
reales, y decidir el alojamiento permanente de Prometheus/Grafana.

## Addendum: API capture and first durable end-to-end execution (20 December 2026)

The API CD is now independent from the Monitoring Job. The least-privilege
OIDC principal received `Container Apps Operator` only on `fdmlop-aca-env` and
`Managed Identity Operator` only on the existing
`fdmlop-monitoring-producer` identity. No Storage, secret, resource-group, or
subscription-wide permissions were granted. Azure CLI's first-identity path
failed before assigning a null identity; the CD now uses the documented ARM
`UserAssigned` identity shape and does not create a system identity.

[Run 50563006527](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/runs/50563006527)
completed successfully with the previously attested API source
`f9766b9eee5eb2e44ac7773f153d011f09f86d38` and OCI index
`sha256:b90253eb129a6522501cc5548fad6ad9596673ac24a2dc42fa7780a8afec6ad0`.
It verified provenance, readiness, prediction parity, protected metrics, the
assigned producer identity, and `/monitor`. The deployed API remains 0–1
replicas and has only the minimized Queue capture enabled.

A controlled synthetic test submitted 33 requests, then ran the existing
manual Job `fdmlop-monitoring-job-2ly7lh2`. Its real Azure log reported
`received=33`, `persisted=33`, `duplicates=0`, and `invalid=0`; baseline
evidence was idempotent. This validates bounded pagination across the 32-message
boundary and Queue-to-Blob persistence before deletion. The resulting 33-event
window correctly reported `insufficient_data` and Evidently `pending`; it is
not evidence of a 1,000-observation drift decision, duplicate recovery, or
malformed-message quarantine. The Job remains Manual and unchanged at 0.5 vCPU
and 1 GiB. Cost Management had not yet populated priced usage.

## Addendum: Evidently and build-once promotion (20 December 2026)

The 1,000-event baseline-derived window was persisted in Azure. Its first Job
run returned `normal` for the calibrated policy but Evidently rejected
partially-present lineage fields. `fraud-monitoring-features/v1` now requires
numeric input/score columns, binary categorical indicators, and closed lists
of excluded metadata and historical labels. Missing, unapproved, nonnumeric,
or nonbinary fields fail closed. The Manual execution
`fdmlop-monitoring-job-j8wlft4` then completed in 74 seconds with
`evidently_state=completed`, reusing persisted events with zero Queue reads.

The first Job CD also exposed that CI validated but did not publish the Job.
The permanent Build once, deploy many correction exports the approved image
from `validate`; `publish_monitoring` loads, publishes, rescans and attests
that exact artifact without rebuilding. [Run 50578591715](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/runs/50578591715)
passed. Its promoted digest is
`sha256:6dba381f86b1d9edf7e6de6d41831e261bc7ee2b392d7dcc0a06746bdebbd480`.
The already-valid Azure Job was not redeployed for this pipeline-only change.

Local deterministic tests cover pages through 1,000, duplicate blobs, safe
quarantine, persistence-before-delete and interrupted-batch recovery. Azure
has real 33-event paging and 1,000-event persistence evidence, but lacks an
isolated test-scenario partition: the Job aggregates all persisted events.
Running synthetic drift/fault scenarios now would contaminate the operational
window. A versioned scenario field or approved isolated retention path requires
an explicit design decision.

## Addendum: isolated test design and corrected statistical windows (20 December 2026)

The approved design reuses the existing Storage account and ACA Consumption
environment, but creates a separate manual test plane only after explicit
infrastructure approval. `infra/azure/monitoring_test_isolation.bicep` builds
and lints cleanly. Its read-only `what-if` lists ten creations and one deliberate
update: UAMI `fdmlop-monitoring-test`, Queue `monitoring-test-events`, Blob
containers `monitoring-test-events` and `monitoring-test-reports`, Manual Job
`fdmlop-monitoring-test-job`, and five resource-scoped RBAC assignments. It
ignores the API, operational Job, both ACA environments, operational identities
and all existing Storage data.

Storage lifecycle is a singleton policy, so the module carries forward the two
operational rules (`monitoring-events/events/`: 30 days;
`monitoring-reports/`: 180 days). Its only additions are 7 days for
`monitoring-test-events/events/` and 30 days for `monitoring-test-reports/`.
The test identity is Queue processor on the test Queue and Blob contributor on
the two test containers only. The OIDC principal is Job Contributor on the test
Job and Storage Queue Data Contributor on the test Queue only; Azure has no
narrower built-in Queue sender role. It receives no operational Queue, Blob,
secret or Storage-account scope.

The local `recent_events()` defect is corrected with
`monitoring-window-policy/v1`: a UTC seven-day `[start, end)` observed-time
interval, no widening to meet the 1,000-row minimum, daily Blob-prefix reads,
deterministic `(observed_at_utc, event_id)` ordering and a SHA-256 identity of
the selected immutable events. Late arrivals are included only if their event
timestamp is in bounds. Future, malformed, out-of-window and duplicate events
are excluded with counters. Retention and analytical selection are independent.
Report metadata records bounds, count, contract, baseline, policy and identity.

`MONITORING_OPERATIONAL_CUTOVER_UTC` is now an optional, timezone-aware
parameter of the same policy. When it is eventually set, the effective start
is `max(now - seven days, cutover)`; a future cutover safely yields an empty
`insufficient_data` window. The default is unset, so no operational event has
been excluded. The manifest records the configured cutover and the eligibility
criterion. A definitive value must be selected only after the isolated tests
finish; it necessarily excludes any genuine traffic before that UTC instant as
well as the historical synthetic events.

Focused validation passed **35 tests** and Ruff passed. The tests cover
inclusive/exclusive bounds, late events, invalid/future timestamps,
deterministic ordering, duplicates, 999/1,000 sample boundaries, reproducible
data identity and container isolation. No image was rebuilt, object published,
or Azure resource created or changed.

### Historical synthetic events and activation gate

The prior 33 and 1,000 synthetic operational events cannot be identified
*unambiguously* from Blob payloads: `monitoring-event/v1` has no scenario ID
and immutable names contain only date/event ID. Job/API log timestamps permit
documented correlation but not safe deletion, move or reclassification. They
remain intact. Before automatic scheduling, either wait for a clean documented
seven-day observed-time boundary or authorize an evidenced, one-time exclusion
registry outside the production event contract. The isolated test plane is the
preferred path for every future synthetic drift and fault scenario.

### Pending automation, observability and cost decision

After isolated scenarios pass, the proposed schedule is daily at 02:00 UTC,
one active execution, 900-second timeout and retry limit two. A preflight must
refuse concurrent work. Failed runs, `insufficient_data` and report failures
are distinct states and must be persisted and alerted. ACA Consumption charges
only active Job execution. A conservative validation-only envelope of one
15-minute 0.5-vCPU/1-GiB Job per day is 13,500 vCPU-seconds and 27,000
GiB-seconds/month before retries; 1,000 2-KiB synthetic events/day retained
seven days are about 14 MiB before report overhead. These are usage estimates,
not a promise of zero billing: they must be compared with the active
Consumption grant and Brazil South meter in Cost Management after billing
latency. Metric/log retention, not the short-lived test Blobs, is the main cost
uncertainty. Azure
Managed Prometheus + Managed Grafana offers Entra integration but introduces
managed workspaces and unverified Student-credit costs. Self-hosting requires
durable storage and loses reliable scale-to-zero; a third-party free tier adds
an external trust boundary and credentials. No option is treated as zero cost.
Keep local Compose plus Azure platform metrics until a measured cost/retention
decision authorizes a new resource.
