# Fase 5 — Diseño Azure y validación previa al despliegue

> **Actualización de implementación — 13 de diciembre de 2026.** La sección
> inicial conserva el diseño previo como trazabilidad. Fue sustituido por la
> implementación autorizada: Brazil South, Container Apps Consumption, Bicep,
> presupuesto USD 5, OIDC y CD. El informe verificable es
> [PHASE_5_IMPLEMENTATION_REPORT.md](PHASE_5_IMPLEMENTATION_REPORT.md).

## Estado y límite de autorización (histórico, sustituido)

Diseño e IaC local preparados; la sesión Azure CLI fue autenticada por el
propietario y se realizaron consultas de sólo lectura. No se crearon recursos,
grupos, identidades, registros, secretos ni cargos. La autorización actual no
permite `az deployment ... create`, registrar proveedores, habilitar facturación
ni contratar servicios.

## Arquitectura inicial

```mermaid
flowchart LR
  Client[Cliente HTTPS] --> ACA[Container Apps Consumption]
  GHCR[GHCR: digest atestado] --> ACA
  ACA --> Champion[Champion inmutable]
  ACA --> Metrics[/metrics]
  ACA --> Blob[Blob LRS opcional]
  Job[Container Apps Job opcional] --> Blob
  Metrics --> Monitor[Azure Monitor inicial]
  Monitor --> P6[Prometheus/Grafana Fase 6]
  Actions[GitHub Actions] --> OIDC[Entra workload identity]
  OIDC --> CD[Promoción por digest]
```

| Servicio | Decisión inicial | Justificación y condición |
| --- | --- | --- |
| Container Apps Consumption | Sí, arquitectura recomendada | Ejecuta el contenedor Linux amd64, ofrece HTTPS y scale-to-zero. Usar 0.5 vCPU/1 GiB, una réplica máxima y concurrencia 1. |
| GHCR | Sí | La imagen pública, escaneada y atestada se referencia por digest. No incorporar ACR salvo que GHCR deje de ser admisible. |
| Entra ID + OIDC | Sí, antes de CD | Usar identidad administrada asignada por usuario con credencial federada de GitHub y rol limitado al grupo de recursos; evita secretos y una app Entra propia. |
| Bicep | Sí | `infra/azure/` es reutilizable; parametriza región, imagen, escala y persistencia sin tocar el contrato/modelo. |
| Logs persistentes | No en el baseline | El entorno declara `destination: none`; las métricas de plataforma continúan disponibles. Evita retener consola/payloads y coste no presupuestado. |
| Blob Storage LRS | No por defecto; opcional Fase 6 | Sólo para ventanas agregadas/anónimas de drift, informes Evidently o evidencia. Nunca almacenar payloads raw por defecto. |
| Container Apps Jobs | No en Fase 5; candidato Fase 6 | Programará Evidently sólo cuando haya datos productivos minimizados y una política de retención aprobada. |
| Azure Monitor | Métricas/plataforma mínimas | Métricas estándar ayudan al diagnóstico y no dependen de la computadora. Limitar logs y retención para evitar coste/exposición. |
| Prometheus/Grafana | No en baseline; decisión Fase 6 | Azure Managed Prometheus/Grafana requiere proveedores y costes a validar; una VM gratuita no ofrece por sí sola operación segura/gestionada. |
| MLflow/DagsHub | Referencia, no nuevo servicio | La trazabilidad existente se conserva; integrar sólo con URL/credenciales y política aprobadas. |

### Justificación de la configuración inicial

| Parámetro | Valor | Justificación | Validación posterior obligatoria |
| --- | --- | --- | --- |
| CPU y memoria | 0.5 vCPU / 1 GiB | Es un par admitido por Consumption y deja margen inicial para FastAPI, XGBoost, Python y OpenMP sin sobredimensionar la demo. | Medir RSS, CPU, cold start y latencia p50/p95 en la revisión ACA. Subir sólo si hay OOM, throttling o SLO incumplido. |
| Mínimo de réplicas | 0 | Mantiene coste de cómputo nulo sin solicitudes. | Medir cold start externo; cambiar a 1 sólo con estimación y aprobación. |
| Máximo de réplicas | 1 | Límite de gasto y de superficie operativa; suficiente para la demostración de una API de inferencia. | No es alta disponibilidad ni absorbe picos: aumentar tras prueba de carga y presupuesto. |
| Concurrencia HTTP | 1 | Evita competir por CPU/OpenMP entre inferencias y hace trazable la primera medición. | Probar 1, 2 y 4 solicitudes sólo si se autoriza carga; conservar el menor valor que cumpla SLO. |
| Imagen | Digest GHCR `sha256:d6fe…c640` | Es la imagen Fase 4 escaneada, atestada y validada con el champion inmutable. | Tras deploy: inspeccionar revisión/digest, `/ready`, fixtures, hash y 24 rondas/umbral 0.5. |

No hay una prueba adicional de dimensionamiento que pueda sustituir la ejecución
real en ACA: red, pull, cold start y límites del runtime son propios del servicio.
La validación previa ya cubre imagen Linux amd64, pruebas y paridad local/Docker.
La primera autorización de despliegue deberá incluir una prueba controlada de
arranque en frío/caliente, una sola solicitud y carga limitada, con tope de una
réplica y un límite temporal explícito.

## Coste y disponibilidad

Container Apps Consumption incluye por suscripción y mes 180,000 vCPU-s,
360,000 GiB-s y 2 millones de solicitudes. Una app con cero réplicas fuera del
tráfico no consume cómputo; una réplica mínima cobra aun inactiva. El crédito
Azure for Students es USD 100 por 12 meses, no una garantía de que todos los
servicios/regiones sean elegibles ni una cuota ilimitada.

| Escenario | Configuración y objetivo | Riesgo/coste que debe validarse antes de crear |
| --- | --- | --- |
| USD 0 | `minReplicas=0`, `maxReplicas=1`, sin Blob/Jobs/Log Analytics, tráfico bajo las franquicias. | Cold start, salida de red o servicios auxiliares pueden romper el cero. No es una garantía. |
| < USD 5 | Igual; Blob LRS sólo para pocos MiB agregados, logs mínimos y alerta conservadora. | Validar calculadora por región; expirar informes y ventanas de datos. |
| < USD 10 | Una ventana semanal de Job para drift real y almacenamiento limitado; API aún scale-to-zero. | Los Jobs, la ingestión de logs y la transferencia deben tener tope/alerta. |
| < USD 15 | Ensayo temporal de `minReplicas=1` o mayor frecuencia de observabilidad. | Una réplica caliente puede exceder el umbral; no habilitar sin cálculo y aprobación. |

Con 0.5 vCPU y 1 GiB, las franquicias equivalen aproximadamente a 100 horas de
réplica activa mensual (180,000 / 0.5 y 360,000 / 1 segundos). Con 0.25 vCPU y
0.5 GiB alcanzan aproximadamente 200 horas; réplicas simultáneas, Logs, Blob,
Jobs, egreso y otros servicios reducen esos márgenes. Una réplica de 0.5 vCPU y
1 GiB activa todo un mes consumiría 1,296,000 vCPU-s y 2,592,000 GiB-s: excede
ambas franquicias antes de considerar otros cargos. Por ello una réplica fija no
es parte del presupuesto inicial.

La estimación vinculante se hará con Azure Pricing Calculator después de conocer
región, saldo y precios efectivos. Antes de desplegar, se propondrá un presupuesto
y una alerta por debajo de USD 5; se conservará el spending limit de Students.

### Presupuesto recomendado por componente

| Componente | Baseline Fase 5 | Estimación mensual | Control de límite |
| --- | --- | ---: | --- |
| Container Apps API | 0.5 vCPU/1 GiB, `min=0`, `max=1`; tráfico académico bajo 180,000 vCPU-s, 360,000 GiB-s y 2 M solicitudes. | USD 0 esperado dentro de franquicias; no garantizado. | Una réplica, concurrencia 1, escala a cero y digest fijo. |
| Entorno ACA | Consumption only, sin VNet ni perfil dedicado. | USD 0 esperado. | No añadir VNet, Dapr ni perfiles dedicados al baseline. |
| GHCR | Imagen ya publicada. | USD 0 de Azure. | No duplicar en ACR. |
| Azure Monitor | Métricas estándar y actividad; logs persistentes desactivados. | USD 0 esperado. | Sin Log Analytics/diagnóstico hasta aprobar volumen y retención. |
| Blob LRS | No creado en Fase 5. | USD 0. | Fase 6: datos agregados, cuota/tamaño y ciclo de vida explícitos. |
| Evidently Job | No creado en Fase 5. | USD 0. | Fase 6: un Job semanal 0.5/1 GiB de 15 min usaría ~1,800 vCPU-s y ~3,600 GiB-s/mes, antes de logs/Blob. |
| Prometheus/Grafana | No creado en Fase 5. | USD 0. | No aceptar coste/scraping continuo sin estimación y SLO. |
| VM gratuita | No usada. | USD 0 sólo si aplica el beneficio y se controla disco/IP/egreso. | No sustituye el servicio administrado: requiere hardening, parches, backup y alerta. |
| **Total inicial** | API + métricas de plataforma, sin almacenamiento/Jobs/VM. | **USD 0 esperado; objetivo < USD 5.** | Revisar Cost Analysis y alerta antes/después del primer despliegue. |

Azure Monitor indica que métricas estándar y activity logs son gratuitos, pero
logs se cobran por ingestión/retención; el primer tramo Analytics de 5 GB por
cuenta de facturación no elimina la necesidad de limitar datos. La oferta actual
de Students muestra 750 horas mensuales de B1s, B2pts v2 y B2ats v2 por 12 meses,
pero disco, IP, transferencia, seguridad y operación no quedan resueltos por la
hora de cómputo. Las fuentes vigentes se enlazan al final de este documento.

## Scale-to-zero frente a réplica activa

`minReplicas=0` es la opción inicial: evita coste de cómputo inactivo, pero el
primer request puede experimentar cold start. `minReplicas=1` reduce latencia,
pero consume CPU/memoria idle y puede exceder el presupuesto. Las métricas no
deben sondear `/ready` desde fuera cada minuto: usar métricas de plataforma,
logs con muestreo y un chequeo sintético de baja frecuencia. El drift requiere
eventos productivos reales minimizados y consentidos, no sólo replay histórico.

## Validación real de suscripción — 13 de diciembre de 2026

| Control | Resultado | Límite o acción |
| --- | --- | --- |
| Suscripción efectiva | `Azure for Students`, estado `Enabled`; identidad autenticada en su directorio. | Los identificadores se omiten de la evidencia versionada. |
| Permiso de la identidad | `Owner` en el alcance de la suscripción, verificado mediante RBAC en modo lectura. | Es suficiente para Bicep/OIDC, pero el CD recibirá un rol limitado en un grupo de recursos nuevo. |
| Crédito, consumo y vencimiento | El propietario verificó en Education USD 100/100, consumo de diciembre USD 0.00 y vencimiento 22/11/2027. | No se consumió crédito durante esta revisión. |
| Límite de gasto | La API de ARM no expuso esta política a través de la CLI instalada; no se cambió configuración. | Confirmación manual requerida antes de desplegar: **Subscriptions → Azure for Students → Overview/Properties** debe mostrar *Spending limit: On*. No seleccionar *Remove spending limit*. |
| Regiones | La suscripción expone 65 regiones físicas. `brazilsouth`, `eastus2`, `southcentralus` y `westus2` son candidatas visibles; `Microsoft.App` las anuncia para Container Apps. | Elegir una sola región tras revisar latencia desde Perú, capacidad al crear y precio de la calculadora. |
| Proveedores | `Microsoft.App`, `Microsoft.ManagedIdentity`, `Microsoft.Storage`, `Microsoft.OperationalInsights`, `Microsoft.Insights` y `Microsoft.Dashboard`: `NotRegistered`. | No se registraron por esta autorización. App e identidad son bloqueo de ACA/OIDC; Storage/Monitor/Dashboard sólo cuando se aprueben sus módulos. |
| Cuotas y elegibilidad | La oferta pública incluye Container Apps y beneficios de VM; las cuotas efectivas por región no se revelan hasta el flujo de creación. | Azure for Students no debe presumirse ilimitado ni apto para aumentos de cuota. Validar en **Quotas** y en la página de creación antes de confirmar el despliegue. |

La CLI no permite demostrar de forma no intrusiva una asignación de capacidad de
Container Apps en una región sin registrar el proveedor o iniciar el flujo de
creación. Ése es un control pendiente explícito, no una validación inferida.

## Controles de observabilidad y drift

Las métricas de plataforma y los eventos de Azure Monitor no necesitan una
computadora encendida. No se instalará un scraper externo que consulte `/ready`
cada minuto porque despertaría la app y sesgaría coste y métricas. Un chequeo
sintético de baja frecuencia sólo se decidirá cuando se defina SLO y presupuesto.

Para drift, una futura Container Apps Job recibirá ventanas de producción reales
minimizadas: estadísticos, conteos, distribución y una muestra aprobada; nunca
payloads crudos por defecto. Blob LRS tendrá TLS, acceso público desactivado y
retención explícita. Evidently comparará esas ventanas contra una referencia
aprobada; el replay histórico sigue siendo una prueba de regresión, no evidencia
de drift productivo. Prometheus/Grafana y MLflow/DagsHub quedan fuera hasta que
se aprueben retención, credenciales, coste y responsabilidad operativa.

### Compatibilidad prevista con Fase 6

Fase 6 puede operar independientemente de la computadora mediante métricas de
plataforma de Azure, un Job ACA programado para Evidently y Blob para sus informes
agregados. El Job se programa en UTC, finaliza al completar y comparte el mismo
entorno que la API; no se deja un proceso Python permanente. La ventana será
real, anonimizada y con mínimo de muestra definido antes de activar alertas.

No se recomienda prometer Prometheus y Grafana persistentes dentro del umbral de
USD 5 sin una estimación específica: Managed Prometheus cobra muestras y Azure
Managed Grafana Essential está en preview, sin SLA ni alertas; Standard añade
cargos. Ejecutarlos en una VM gratuita desplaza el riesgo a parches, disco,
firewall, secretos y disponibilidad. La decisión profesional para Fase 6 será:
primero Azure Monitor y Evidently; después, aprobar Managed Grafana/Prometheus o
una VM endurecida sólo si sus costes y SLO justifican esa complejidad.

## Evidencias locales del 13 de diciembre de 2026

- Azure CLI 2.86.0 y Bicep 0.49.2 se usaron para compilar `main.bicep` y
  `main.bicepparam` sin credenciales ni despliegue. El resultado se escribió sólo
  en `tmp/`, que no forma parte de la infraestructura declarativa.
- `az bicep lint --file infra/azure/main.bicep` y `uv run ruff check .` pasaron.
- `uv run pytest --basetemp tmp/pytest` pasó 32 de 32 pruebas con Python 3.14.5.
  El directorio temporal explícito evita una ACL ajena ya existente bajo el
  temporal de Windows; no se cambiaron pruebas ni artefactos.
- El SHA-256 de `app/artifacts/XGBoost.ubj` es
  `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4`.
  No hubo entrenamiento, sustitución del champion ni cambio de umbral/rondas.

## Secuencia de implementación propuesta

1. El propietario confirma manualmente *Spending limit: On*, región elegida y
   cuota/capacidad visibles en Portal. Para esta primera demo se recomienda
   evaluar Brazil South por proximidad, frente a East US 2 por disponibilidad;
   no elegir por cercanía sin comparar la calculadora.
2. Con autorización, registrar sólo `Microsoft.App`; crear un grupo de recursos
   con etiqueta de expiración y un presupuesto/alerta antes de cualquier compute.
3. Registrar `Microsoft.ManagedIdentity`, crear una identidad administrada
   asignada por usuario y su credencial federada limitada a `main`/entorno de
   producción; asignarle un rol de despliegue mínimo sobre ese grupo. No usar el
   rol Owner de la persona ni secretos estáticos en CI.
4. Ejecutar `what-if`, revisar el digest, región y coste; desplegar mediante
   Bicep la revisión ACA sin componentes opcionales.
5. Medir arranque frío/caliente, `/health`, `/ready`, `/predict`, `/metrics`,
   OpenAPI, siete fixtures de paridad, SHA del champion y configuración efectiva
   de 24 rondas/umbral 0.5. Registrar URL, revisión y digest.
6. Habilitar CD por OIDC con verificación de atestación, despliegue por digest,
   smoke, paridad, promoción controlada y rollback al digest anterior aprobado.
7. Sólo tras datos productivos y política de privacidad, aprobar Blob y Job
   Evidently; evaluar la observabilidad persistente de Fase 6 por separado.

## Acciones que requieren autorización explícita

- Registrar `Microsoft.App`, `Microsoft.ManagedIdentity` y, si aplica después,
  Storage, OperationalInsights, Insights o Dashboard.
- Crear grupo de recursos, presupuesto/alertas, identidad OIDC, credencial
  federada, asignación RBAC, ACA environment/app o cualquier recurso de Blob,
  Job, Monitor, VM, Prometheus o Grafana.
- Habilitar un workflow de despliegue remoto, acceso público/autenticación de la
  API, pruebas externas con tráfico y cualquier gasto de créditos.
- Aumentar réplicas, concurrencia, CPU/memoria, retención, muestreo o recurrencia
  de Jobs fuera de los valores documentados.

## Avance y fuentes

La Fase 5 está al **40 %**: diseño, IaC, validación de la cuenta, costes y
pruebas locales están completados; faltan los pasos remotos autorizados de
proveedor, identidad, despliegue, validación externa, CD y rollback. El proyecto
completo (Fases 0–7) está aproximadamente al **66 %**: Fases 0–4 cerradas y Fase
5 en preparación; Fases 6–7 no se han iniciado. Son estimaciones de avance por
entregables, no sustituyen los requisitos de aceptación.

Fuentes técnicas vigentes: [facturación de Container Apps](https://learn.microsoft.com/azure/container-apps/billing), [pares de recursos de Consumption](https://learn.microsoft.com/azure/container-apps/containers), [Jobs programados](https://learn.microsoft.com/azure/container-apps/jobs), [precios de Azure Monitor](https://azure.microsoft.com/pricing/details/monitor/), [oferta Azure for Students](https://azure.microsoft.com/free/students/) y [federación de carga de trabajo Entra](https://learn.microsoft.com/entra/workload-id/workload-identity-federation).
