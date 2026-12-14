# Model Card — PaySim Fraud XGBoost Champion

## Identidad y propósito

El servicio clasifica transacciones simuladas de PaySim como fraude o no fraude
en tiempo real. El champion es XGBoost nativo UBJ; el serving nunca lo entrena
ni altera.

| Campo | Valor verificado |
|---|---|
| Versión | `1.0.0-local-parity` |
| SHA-256 | `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4` |
| Objetivo | `binary:logistic` |
| Rondas almacenadas / efectivas | 44 / 24 |
| Umbral | 0.5 |
| Runtime | Python 3.14.5, XGBoost 3.4.1 |

El [manifiesto](app/artifacts/manifest.json) versionado es la fuente de verdad
para linaje, columnas y dependencias.

## Datos, contrato y evaluación

El origen es el simulador PaySim. La API recibe seis valores raw, deriva catorce
features deterministas y convierte la matriz a `float32`. Rechaza entradas no
finitas, negativas, fuera de rango o con campos extras. `nameDest` sólo deriva
el indicador merchant y no se retiene en eventos de monitoreo.

Las métricas históricas, que no son métricas de producción actual, son PR-AUC
`0.99988177`, ROC-AUC `0.999999026`, precision a 0.5 `1.0` y recall a 0.5
`0.996520343`. Siete fixtures preservan score con tolerancia absoluta `1e-7`,
clase y umbral. Los IDs históricos MLflow son local
`1d353308f1e3427094a221667f3da9de` y remoto
`2adae7bc49f14c12a24fb18c2c87b60a`; el acceso remoto no se revalidó para esta
entrega y no se afirma disponibilidad actual de DagsHub.

## Limitaciones y uso responsable

PaySim es simulado: no representa necesariamente fraude, distribución,
regulación ni daño de una población real. No hay atributos demográficos aptos
ni etiquetas productivas maduras para evaluar equidad por grupo o desempeño
real. No usar para decisiones automatizadas sobre personas, crédito o sanciones
sin validación legal, humana, de sesgo y de desempeño representativa.

El drift de datos/scores no demuestra deterioro de desempeño. `/predict` no
tiene autenticación, rate limiting distribuido ni WAF; `/metrics` sí requiere
Bearer token.

## Reproducción y monitoreo

Ejecute `uv sync --frozen --all-groups`, `uv run pytest -q` y la validación de
hash del README. Prometheus/Grafana y Evidently se validaron localmente con
tráfico sintético e histórico identificado. El monitoreo Azure continuo sigue
pendiente porque el entorno Express de la API no admite el Job; consulte
[PHASE_6_IMPLEMENTATION_REPORT.md](PHASE_6_IMPLEMENTATION_REPORT.md).
