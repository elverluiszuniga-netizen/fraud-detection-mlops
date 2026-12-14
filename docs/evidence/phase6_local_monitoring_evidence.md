# Evidencia local de monitoreo — 14 de diciembre de 2026

## Alcance y procedencia

Esta evidencia procede exclusivamente de Docker Desktop Linux amd64 en el
equipo local. Se inició el Compose versionado con secretos aleatorios no
versionados, se enviaron 25 solicitudes sintéticas a `POST /predict` y se esperó
un scrape de Prometheus. No se usaron datos reales ni se creó ningún recurso
Azure.

## Resultados observados

| Fuente | Resultado |
|---|---|
| Prometheus `/api/v1/targets` | `fraud-api-local` UP; scrape `http://api:8000/metrics`; sin error |
| Prometheus | 29 solicitudes acumuladas; p95 HTTP `0.00475 s`; RSS `193,388,544 bytes`; CPU `0.0071476 s/s` |
| Docker `stats --no-stream` | API `158.3 MiB`, Prometheus `37.34 MiB`, Grafana `462.7 MiB` |
| Grafana `/api/health` | `database: ok`, versión 13.3.2; [captura](phase6_grafana_health_local.png) |
| Evidently | [HTML](phase6_evidently_local.html) y [captura](phase6_evidently_local.png) generados con `evidently==0.7.23`, baseline/replay controlado, no producción |

La captura [phase6_prometheus_target_local.png](phase6_prometheus_target_local.png)
corresponde al target local en estado `UP`. La métrica de CPU es una tasa de
proceso Prometheus y la medición Docker es una instantánea; no son una garantía
de rendimiento ni una métrica cloud.

El reporte Evidently usa las 25,000 filas del baseline versionado como
referencia y una copia con cambio sintético en `amount`, `type_TRANSFER` y
`type_PAYMENT`. Evidently muestra dos de diez columnas con drift; el resumen
global conserva su umbral por defecto de 0.5 y por ello no declara drift global.
La política calibrada del proyecto, separada de la UI de Evidently, sigue siendo
la fuente para las decisiones `normal`, `warning` y `critical`.

## Límite de la evidencia

El endpoint Azure de inferencia se validó por separado. Este Compose no observa
la API Azure y no mantiene monitoreo 24/7. La ejecución continua del Job,
Evidently, Prometheus y Grafana en Azure continúa pendiente por la
incompatibilidad del entorno ACA Express de la API con Container Apps Jobs.
