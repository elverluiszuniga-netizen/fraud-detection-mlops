# Fase 5 — Implementación Azure

## Estado

Completada el 13 de diciembre de 2026 (Lima). No se inició Fase 6. La API está
publicada en `https://fdmlop-fraud-api.agreeablerock-d29f20a9.brazilsouth.azurecontainerapps.io`.

## Arquitectura efectiva

- Azure Container Apps Consumption en Brazil South, 0.5 vCPU y 1 GiB.
- Escala HTTP de 0 a 1 réplica, concurrencia objetivo 1, HTTPS externo.
- Imagen GHCR por digest, runtime Bookworm mínimo, usuario no root y champion
  inmutable.
- Managed identity `fdmlop-github-oidc`, GitHub OIDC limitado al entorno
  `azure-production` y rol `Container Apps Contributor` sobre una sola App.
- Presupuesto mensual de USD 5; el spending limit de Azure for Students se
  mantuvo activado. No se crearon Blob, Jobs, Log Analytics, Prometheus ni
  Grafana.

El digest de destino del ensayo de rollback fue
`sha256:1f81e4c31e591bec2017e2b921e55d76b5e8aedc861620381cc1317ab521e6bd`.
Es una imagen segura de Fase 5; no es el artefacto anterior con `/metrics`
público.

## Seguridad y controles

`/metrics` requiere Bearer token. El token se genera con `RandomNumberGenerator`,
se guarda como secreto de Container Apps y secreto del GitHub Environment, se
compara con `secrets.compare_digest` y no se imprime. Sin configuración devuelve
503; sin credencial, 401; con credencial inválida, 403.

`RequestBodyLimitMiddleware` limita el cuerpo a 64 KiB antes de pasarlo al
contrato Pydantic y también cuenta cuerpos fragmentados sin confiar únicamente
en `Content-Length`. La medida no es rate limiting distribuido: ACA limita a una
réplica y concurrencia uno, pero una protección global contra abuso requerirá un
gateway/WAF aprobado en una fase futura.

La identidad de GitHub no tiene Contributor sobre el grupo ni permisos RBAC. La
primera ejecución CD falló de forma segura porque el subject OIDC de GitHub usa
IDs personalizados. Se corrigió en Bicep al subject exacto emitido por GitHub;
la ejecución posterior autenticó y desplegó correctamente.

## Evidencia ejecutada

| Control | Resultado real |
| --- | --- |
| CI de seguridad | [run 49200810006](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/runs/49200810006): validación y publicación exitosas. Ruff, 38 Pytest, hash, Docker Linux, HTTP, paridad, Trivy, SBOM, VEX, excepciones y atestación pasaron. |
| CD OIDC | [run 49201179826](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/runs/49201179826): éxito; verificó atestación, digest, readiness, siete fixtures, `/metrics` 401/403/200 y 413. |
| Champion | SHA-256 `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4`; 24 rondas y umbral 0.5 conservados. |
| Endpoints externos | `/health`, `/ready`, `/docs`, `/openapi.json` y `/predict`: 200; `/metrics`: 401 sin token y 403 inválido; cuerpo de 65,537 bytes: 413. |
| Paridad tras rollback | 7/7 fixtures, diferencia máxima de score 0.0, clases idénticas, versión `1.0.0-local-parity`. |
| Rendimiento | 30 inferencias sintéticas calientes secuenciales desde el equipo de despliegue: p50 472.60 ms, p95 994.54 ms, máximo 1257.88 ms. |
| Escala | Tras más de cinco minutos sin HTTP, `replica list` devolvió `[]`; un `/ready` desde cero devolvió 200 en 32,757.38 ms. |
| Recursos | CPU máxima observada 5.25 millicores (1.05% de 0.5 vCPU) y RSS máximo 307.17 MiB (28.6% de 1 GiB). |
| Rollback | CD promovió `sha256:0bf236…0b06`; se volvió de forma controlada al digest seguro `1f81…e6bd`, se comprobó readiness y paridad. |

La medición de latencia incluye DNS, TLS, Internet y el cliente Windows; no es
un benchmark puro del predictor. Las métricas de plataforma son ventanas de un
minuto y no sustituyen observabilidad de Fase 6.

## Coste observado y límites

El diseño esperado es USD 0 dentro de las franquicias Consumption para tráfico
académico y `minReplicas=0`; no es una garantía. Se estableció presupuesto de
USD 5 y no se añadieron servicios auxiliares. Cost Management debe revisarse
después de cerrar el período de facturación. Azure for Students puede aplicar
restricciones futuras de cuota/capacidad.

## Archivos principales

- `app/core/http_security.py`, `app/main.py`, pruebas y `.env.example`:
  seguridad reutilizable de HTTP.
- `infra/azure/`: Bicep de suscripción, identidad, App y parámetros por digest.
- `.github/workflows/deploy_azure.yml`: CD sólo desde CI exitoso de `main`.
- `docs/decisions/005_azure_delivery.md` y
  `docs/operations/phase_5_azure_operations.md`: decisión y operación.

## Riesgos pendientes

- El tiempo de cold start es alto para un SLO interactivo estricto.
- No hay rate limiting distribuido, WAF, retención de telemetría ni drift real;
  requieren la autorización de Fase 6 y una decisión de privacidad/coste.
- Las excepciones de seguridad de Bookworm siguen vigentes sólo hasta el 12 de
  enero de 2027; el gate semanal bloquea su vencimiento o inventario distinto.
- El rollback en modo `Single` es una promoción de digest seguro, no canary.

## Próxima decisión

Fase 6 debe decidir antes de crear recursos: política de datos minimizados para
drift, Blob y Job Evidently, observabilidad persistente, alertas y coste. No se
debe asumir que Prometheus/Grafana caben en el objetivo de USD 5 sin una
estimación aprobada.
