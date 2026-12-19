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
