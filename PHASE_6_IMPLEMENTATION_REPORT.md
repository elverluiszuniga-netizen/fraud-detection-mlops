# Fase 6 — Informe de implementación y gates locales

Fecha de control: 14 de diciembre de 2026 (America/Lima). La fase permanece
abierta: no autoriza publicar imágenes, actualizar la API ni cerrar Fase 6.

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
| Pytest Linux amd64 | **54 passed**, 2 advertencias deprecadas de NumPy desde Evidently, 5.51 s. |
| Ruff format/check | Correcto en `app`, `monitoring` y `tests`. |
| Paridad | Los siete fixtures de referencia preservan scores con `atol=1e-7`, clasificación y contrato. |
| Champion | SHA-256 `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4`; 24 rondas efectivas, umbral 0.5. |
| Durabilidad | Cuatro pruebas: persistir antes de delete, duplicado idempotente, cuarentena minimizada y fallo Blob sin ack. |
| Evidently | Ejecución real en Job Linux: reporte generado con `evidently==0.7.23`. |
| Seguridad | Trivy 0.68.2, SBOM y VEX para ambos artefactos; nueve hallazgos idénticos, sin nuevos; gate individual aprobado. |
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

## Riesgos pendientes y punto de autorización

Los ocho High de Bookworm mantienen excepciones individuales de riesgo bajo
hasta 2027-01-12; el Critical de zlib está cubierto sólo por VEX verificable.
No hay atestación de un digest remoto porque no se publicó ninguna imagen de
Fase 6. Falta únicamente la autorización para el siguiente control remoto:
validación Bicep/what-if y, si procede, creación de Storage, RBAC y Job. No se
ha iniciado esa actividad.
