# Fase 6 — Propuesta de monitoreo continuo y riesgo de modelo

## Estado

Diseño aprobado e implementación local validada el 14 de diciembre de 2026.
Se implementaron la proyección minimizada, el consumidor *at-least-once*, el
baseline compacto, la metodología estadística, Bicep y el stack Compose. La
fundación Storage/RBAC y los dos digests atestados ya existen. El intento
controlado de crear el Job falló porque `fdmlop-aca-env` es un ACA Express
Environment y Azure no admite Jobs en ese tipo de entorno. No se actualizó la
API, no existe Job ni schedule, y se requiere autorización para una alternativa
compatible antes de continuar.

## Arquitectura recomendada

```mermaid
flowchart LR
  Client[Cliente] --> API[ACA: API de inferencia]
  API -->|evento minimizado| Queue[Storage Queue privada]
  Queue --> Job[ACA Job programado]
  Job --> Events[Blob: eventos particionados]
  Job --> Reports[Blob: reportes Evidently y manifiestos]
  Baseline[Baseline compacto versionado] --> Job
  Azure[Azure Monitor y Cost Management] --> Alerts[Alertas operativas]
```

La cola hace durable la aceptación de un evento y separa predicción de
monitoreo. Evidently nunca se ejecuta en la ruta crítica. Si el envío falla, la
predicción conserva su respuesta y se incrementa una métrica de fallo de
captura: se ofrece entrega *best effort* al productor y al menos una vez al
consumidor, no una promesa falsa de cero pérdida.

| Componente | Decisión | Motivo |
| --- | --- | --- |
| Azure Monitor y Cost Management | Reutilizar | Métricas estándar, presupuesto y actividad sin computadora ni scraper. |
| Storage GPv2 LRS | Aprobar después | Queue durable y Blob privado para eventos minimizados/reportes. |
| Container Apps Job | Aprobar después | Lote programado, termina al completar, adecuado para Evidently. |
| Prometheus persistente | No baseline | Scraping frecuente despierta la API scale-to-zero y sus contadores se reinician. |
| Managed Prometheus/Grafana | No baseline | Ingestión/consulta y Grafana Standard no caben demostrablemente en USD 5. |
| VM con Prometheus/Grafana | No recomendada | Disco, hardening, parches, IP y operación no son gratuitos ni fiables. |

## Datos, privacidad y permisos

El evento `monitoring-event/v1` contiene sólo:

```text
event_id, observed_at_utc, source, model_version, model_sha256, deployment_digest,
step, amount, oldbalanceOrg, oldbalanceDest, type, dest_is_merchant,
amount_to_oldbalanceOrg, orig_balance_zero, orig_balance_emptied,
fraud_probability, is_fraud, threshold
```

Se excluyen `nameDest` e identificadores de cuenta. `event_id` es un UUID
técnico para deduplicación. El productor recibe `Storage Queue Data Message
Sender` sólo sobre la cola; el Job recibe `Storage Queue Data Message Processor`
sólo sobre ella y `Storage Blob Data Contributor` sólo sobre los resultados.
Identidades administradas separadas sustituyen claves y SAS persistentes.

El Job escribe lotes comprimidos con manifiesto: `batch_id`, rango, recibidos,
únicos, duplicados, rechazados y hash. Eventos: retención 30 días; reportes:
180 días. Blob será privado, TLS, acceso público desactivado y cifrado en reposo.
Un Blob fallido conserva el mensaje para reintento; tras el límite va a cola de
cuarentena y alerta humana.

## Baseline y metodología

La fuente previa, sólo lectura, contiene PaySim con 6,362,620 filas, hash
`16910f90577b0d981bf8ff289714510bb89bc71bff7d3f220f024e287e4eea6b`, y un
freeze del mismo champion que documenta 25,000 filas, semilla 42, bins, corte
Train 1–320 / Validation 321–400 y referencia histórica desde step 401.

El baseline compacto sin identificadores ya se generó localmente. Su manifiesto
registra hashes de fuente/salida, semilla, filtros, tamaño y periodo; no se
copió el CSV completo ni se etiqueta el replay como producción.

La ventana normal será siete días o 1,000 eventos, lo que ocurra después. Con
menos observaciones: `insufficient_data`. Métricas de desempeño necesitan 1,000
etiquetas reales maduras y 30 positivos; antes: `labels_unavailable` o
`insufficient_positive_labels`.

| Señal | Método | Lectura inicial |
| --- | --- | --- |
| Numéricas | KS, PSI con bins congelados, Wasserstein/IQR | Revisión con Holm p<0.05 y KS D>=0.10; PSI>=0.20 complementa. |
| Categóricas/binarias | Chi-cuadrado, total variation, Jensen-Shannon | Revisión con Holm p<0.05 y TV>=0.05; categorías nuevas explícitas. |
| Calidad | nulos, no finitos, rangos, desconocidos, esquema | Se evalúa por incidencia y volumen afectado, no por p-value. |
| Scores/predicciones | KS/PSI, cuantiles, tasa `score>=0.5` | Prediction drift no prueba concept drift ni desempeño peor. |
| Etiquetas maduras | PR-AUC, ROC-AUC, precision, recall, F2, Brier, log-loss | Sólo con etiquetas reales y latencia documentada. |

Los umbrales KS=0.10, TV=0.05, PSI=0.20 y Holm alpha=0.05 proceden del freeze
histórico. Son criterios de revisión humana, no reentrenamiento. Evidently es
la capa de reporte en la imagen exclusiva del Job; `evidently==0.7.23` generó
un reporte real bajo Python 3.14 durante el gate Linux.

Estados: `insufficient_data`, `normal`, `warning` (cambio práctico y
estadístico o calidad acotada) y `critical` (múltiples señales concordantes,
gran proporción afectada o captura durable rota). La severidad final se
calibrará con bootstrap del baseline y contexto de negocio.

## Dashboards y alertas

Grafana es un dashboard académico opcional, no un servicio siempre encendido.
Si se aprueba Prometheus, las consultas son:

```promql
sum(rate(fraud_api_http_requests_total[5m]))
sum(rate(fraud_api_http_requests_total{status_code=~"2.."}[5m])) / clamp_min(sum(rate(fraud_api_http_requests_total[5m])), 1)
histogram_quantile(0.95, sum(rate(fraud_api_http_request_duration_seconds_bucket[5m])) by (le))
sum(rate(fraud_api_inference_errors_total[15m]))
sum(rate(fraud_api_predictions_total{classification="true"}[15m])) / clamp_min(sum(rate(fraud_api_predictions_total[15m])), 1)
process_resident_memory_bytes
rate(process_cpu_seconds_total[5m])
```

No existe una métrica Prometheus de versión; el panel usará Azure revision/digest
o se añadirá luego una `model_info` de baja cardinalidad. `rate()` tolera resets
dentro de la ventana, pero no recupera series de réplicas apagadas.

| Severidad | Señal | Respuesta |
| --- | --- | --- |
| Crítica | API no lista, cuarentena, captura durable rota | Investigar identidad/servicio; no reentrenar. |
| Alta | errores/latencia sostenidos, coste >=80% | Revisar revisión, escala y Cost Management. |
| Media | drift material, tipos desconocidos, score shift | Revisar ventana/datos y solicitar etiquetas. |
| Baja | muestra insuficiente, reset, alerta recuperada | Registrar y esperar volumen; evitar paging. |

## Coste mensual estimado

| Escenario | Estimación | Notas |
| --- | ---: | --- |
| Baseline actual | USD 0 esperado | ACA existente, métricas estándar y presupuesto; consumo disponible actual USD 0. |
| Queue + Blob + Job diario 0.25/0.5 GiB, 10 min/día | USD 0–0.25 | 4,500 vCPU-s y 9,000 GiB-s/mes; bajo las franquicias si el total sigue bajo 180k/360k. |
| Managed Prometheus + Grafana | No presupuestable < USD 5 | Cobra samples ingestados/consultados; Grafana Standard cobra por hora. |
| Prometheus/Grafana propios ACA 24/7 | > USD 5 probable | 0.25/0.5 GiB consume 657k vCPU-s y 1.314M GiB-s/mes antes de disco. |
| Scrape de API cada 15 min | > USD 5 probable | Cinco minutos de enfriamiento puede mantenerla activa ~8 h/día y agotar franquicias. |
| VM gratuita | No aprobada | La cuota de compute no garantiza disco, red, mantenimiento ni disponibilidad. |

Son estimaciones de diseño; antes de crear se validarán región, SKU, cuota y
Azure Pricing Calculator. Las franquicias ACA son compartidas por suscripción.

## Pruebas posteriores

1. Fixtures sin drift, drift numérico/categórico, nulos, score shift e
   insuficiencia de muestra.
2. Productor sin `nameDest`, idempotencia y fallo de Queue.
3. Consumidor con duplicados, reinicio, Blob caído, cuarentena y hash.
4. Job sin reporte con muestra insuficiente; replay marcado histórico.
5. Ruff, Pytest, hash, 24 rondas, threshold 0.5 y siete fixtures antes/después.

## Autorizaciones necesarias

1. Registrar `Microsoft.Storage` y crear Storage GPv2 LRS privado, Queue,
   contenedores, lifecycle y RBAC de mínimo privilegio.
2. Modificar API/publicar imagen para productor durable, métrica de captura e
   identidad administrada.
3. Crear Container Apps Job, su imagen de monitoreo, schedule y roles.
4. Generar/almacenar el baseline compacto bajo esta política.
5. Escoger Grafana/Prometheus sólo si se aprueba su coste y exposición aparte.
