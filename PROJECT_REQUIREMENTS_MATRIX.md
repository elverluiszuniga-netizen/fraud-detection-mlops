# Matriz de trazabilidad académica

Requisitos consolidados del PDF oficial (P, páginas según el visor), de la actualización local `requisitos del proyecto.txt` (T) y de la solicitud de Fase 0 (S). Todos los controles de entrega están pendientes de ejecución. El run y las métricas del módulo anterior son evidencia histórica reutilizable y requieren validación de acceso.

| ID | Origen | Requisito obligatorio | Evidencia de aceptación | Fase |
|---|---|---|---|---:|
| R01 | P1–3, T3 | Repo público, historia, versión 1.0.0, estructura profesional, workflow, fuentes modulares y configuración de infraestructura | URL GitHub, tag/release y árbol del commit final; configuración de despliegue versionada sin secretos | 1, 4, 7 |
| R02 | P1–3, T3–4 | Problema de clasificación supervisada y diccionario raw/derivado, mejor modelo, stack, flujos, métricas y conclusiones | README con arquitectura, instrucciones reproducibles, curls y resultados con su procedencia | 2, 7 |
| R03 | P1, T3 | Champion en `app/`; PDF especifica `.pkl`. Script de entrenamiento e inferencia y archivo de referencia en esquema docente | Aceptación docente del UBJ con hash, CLI entrenable bajo opt-in, CLI de scoring con paridad, baseline versionado y decisión de formato/ubicación | 1, 2, 6 |
| R04 | P3, T2 | PaySim y corte de referencia/producción 400/401 | Manifiesto, prueba de corte y reporte con origen de cada ventana | 1, 6 |
| R05 | T3–4 | Dependencias aisladas y versionadas | Python fijado, `uv.lock`, `requirements.txt` exportado, sincronización congelada validada en entorno limpio | 1, 4 |
| R06 | P1, T4 | GitHub Actions, Ruff, Pytest y bloqueo automático | Ejecución verde y ejecución negativa controlada sin publicación/deploy, checks requeridos de rama | 4 |
| R07 | T3–4 | Imagen Docker con API, modelo y dependencias; publicación automática en registry público | Dockerfile, job de integración, digest y pull anónimo reproducible | 3, 4 |
| R08 | P1, T4 | Cloud con CD tras controles y HTTPS pública con POST JSON en tiempo real | Run CI/CD con digest, despliegue exitoso, respuesta remota de smoke y URL activa para el docente | 5 |
| R09 | P2, T4 | `/metrics` y `/monitor`, Prometheus 9090 y Grafana 3000, solicitudes, latencia, CPU y RAM | Scrape HTTPS autenticado del target Cloud, dashboards y tráfico real de prueba con marcas de tiempo | 6 |
| R10 | P2, T4 | Data Drift Evidently AI | Reporte HTML generado con baseline y ventana identificados, captura y distinción replay/live | 6 |
| R11 | P2, T4 | Experimentos y artifacts MLflow con modelo trazable | Links accesibles al experimento y al run, tabla local/remoto, manifiesto y verificación de hash | 1, 7 |
| R12 | T4, S | Model Card con uso, límites, equidad donde sea evaluable y reproducibilidad | Model Card con limitaciones del simulador, explicación de ausencia de grupos aptos y linaje | 7 |
| R13 | P3, T5 | Classroom y envío de repo/servicio al docente, evidencia real en README y congelación final | Registro de entrega, URLs públicas, capturas CI/Grafana/Evidently, release final y SHA de referencia | 7 |

## Estado de preparación académica — 14 de diciembre de 2026

Esta sección prevalece sobre estados históricos de fases anteriores. Distingue
evidencia local, remota y pendiente; no convierte trabajo planificado en un
requisito cumplido.

| Requisito | Estado actual | Evidencia y límite transparente |
|---|---|---|
| R01 | Parcial | Repositorio y `main` públicos; falta tag/release académico final autorizado. |
| R02 | Parcial | README, contrato, diagramas, URL HTTPS y predicción pública verificada; conclusiones de entrega aún dependen del commit/publicación final. |
| R03 | Parcial | Champion UBJ íntegro, CLI/paridad y manifiesto; queda decisión docente si exige extensión `.pkl`. |
| R04 | Cumplido localmente | Corte histórico/producción 400/401 y baseline versionado; replay no equivale a producción. |
| R05 | Cumplido | Python 3.14.5, `uv.lock`, requisitos exportados y ejecución Linux ya evidenciada. |
| R06 | Cumplido para CI | Checks, seguridad, SBOM/VEX/atestación y CD manual por digest; no se ejecuta un despliegue por push. |
| R07 | Cumplido | Imagen Linux amd64 publicada por digest, pull/análisis previos, usuario no root y paridad documentada. |
| R08 | Cumplido | API Azure HTTPS disponible; el 14-dic `POST /predict` respondió 200 sobre dato sintético. |
| R09 | Parcial | `/metrics` protegido y stack local Prometheus/Grafana con target UP, requests, latencia, CPU/RAM. `/monitor` está probado localmente, pero la revisión Azure vigente aún devuelve 404; no existe monitoreo cloud continuo. |
| R10 | Parcial | Evidently 0.7.23 y reglas de drift validados localmente con baseline/replay controlado; falta Job Azure, reporte Blob y ventana de tráfico real. |
| R11 | Parcial | Manifiesto conserva IDs MLflow; disponibilidad remota DagsHub no fue revalidada. |
| R12 | Parcial | [MODEL_CARD.md](MODEL_CARD.md) agregado con linaje, límites y equidad; requiere revisión final docente. |
| R13 | Pendiente | Falta autorización para publicar cambios finales, crear tag/release y enviar por el canal docente. |

## Consultas al docente

- Fecha y cierre. El PDF indica sábado 12 de diciembre de 2026 y dos semanas. El TXT indica viernes 12, 11:59 p. m. y dos semanas y media. El calendario confirma viernes 11 y sábado 12. La meta interna es viernes 11 de diciembre de 2026, Lima. Confirmar hora, timezone, canal, congelación y criterio respecto al último commit del día 12. Preparar Classroom más correo o WhatsApp para cumplir ambas fuentes.
- Formato. Confirmar `app/artifacts/XGBoost.ubj` frente al literal `app/*.pkl`. El TXT ilustra `baseline.pkl`; confirmar un baseline comprimido con esquema y manifiesto. Si se exige pickle, escalar antes de elegir un empaquetado adicional. El UBJ y su umbral son los de referencia.
- Evidencia de monitoreo. Confirmar si Grafana y Prometheus en Compose pueden observar la API Cloud durante la evaluación y si el replay Evidently con tráfico sintético identificado satisface la demostración. Si se requiere disponibilidad continua o monitoreo duradero en Cloud, presupuestar alojamiento separado.

## Mejoras profesionales propuestas

`/health`, `/ready`, API stateless, digest y rollback, logs estructurados, controles de acceso, límites de abuso, política de datos y prueba con modelo independiente. El grado de portabilidad se probará en Fase 8. Jenkins, Kubernetes y múltiples proveedores son ejemplos o extensiones fuera del mínimo. El reto de equidad se documentará con evidencia del dataset.

## Avance verificado en Fases 1 y 2

| Requisito | Estado | Evidencia local |
|---|---|---|
| R01 | Parcial | Estructura modular inicial con `app/core`, `app/fraud`, artifacts, tests y documentación. Sin repositorio remoto, workflow ni release. |
| R03 | Parcial | Champion UBJ copiado con SHA-256 verificado, manifiesto portable, predictor y CLI de entrenamiento protegido. La aceptación docente de UBJ frente a `.pkl` sigue pendiente. |
| R05 | Parcial | Python 3.14.5, `pyproject.toml`, `uv.lock`, `requirements.txt`, `.venv` y sincronización congelada local. La resolución también se instaló y ejecutó en Linux amd64 durante la Fase 3. |
| R07 | Parcial | Dockerfile Linux amd64 multietapa, usuario no root, healthcheck y 26 pruebas dentro del contenedor. Falta publicación automática a un registry público. |
| R11 | Parcial | Manifiesto enlaza IDs MLflow local y remoto de la auditoría. No se modificó tracking ni se revalidó la disponibilidad remota. |
| R02 | Parcial | README con problema, flujo, contrato, comandos, ejemplo HTTP y resultados locales y Docker verificables. Conclusiones finales y evidencia publicada siguen pendientes. |
| R09 | Parcial | API local expone `/metrics` con solicitudes, latencias, inferencia, clases y errores. Faltan `/monitor`, Prometheus, Grafana y evidencia Cloud. |
| R04, R06–R08, R10, R12–R13 | Pendiente | Corresponden a fases posteriores. |

## Avance verificado en Fase 4

Esta sección sustituye el estado parcial anterior para los requisitos cubiertos
por Fase 4. La evidencia remota está en la ejecución verde
`49128564234`; la evidencia de cierre y los límites están en
`PHASE_4_IMPLEMENTATION_REPORT.md`.

| Requisito | Estado | Evidencia verificada |
|---|---|---|
| R01 | Parcial | Repositorio público, `main` publicado y workflow con acciones fijadas. Falta el release académico final de Fase 7. |
| R05 | Cumplido para Fase 4 | Python 3.14.5, `uv.lock`, sync congelado y pruebas tanto locales como Linux amd64. |
| R06 | Cumplido para Fase 4 | Ruff, 32 pruebas, hash, gate Trivy/VEX/inventario, artefactos 35 días y escaneo semanal. |
| R07 | Cumplido | Imagen Linux amd64 publicada en GHCR por digest, SBOM, atestación, pull anónimo y ejecución funcional/paridad posteriores a la auditoría. |
| R08 | Preparación validada; ejecución pendiente | Azure for Students activa y Owner verificados en lectura; Bicep compilado. `Microsoft.App` sigue sin registrar, y aún se requieren región/capacidad, presupuesto, autorización de Fase 5 y despliegue HTTPS externo. |
| R09–R13 | Pendiente | Permanecen fuera del alcance de Fase 4. |

## Avance verificado en Fase 5

| Requisito | Estado | Evidencia verificada |
|---|---|---|
| R08 | Cumplido para Fase 5 | HTTPS público ACA, `/predict` JSON, digest inmutable, OIDC, CI/CD y rollback seguro. Ver [informe](PHASE_5_IMPLEMENTATION_REPORT.md). |
| R01 | Parcial | Infraestructura Bicep, workflow CD y documentación operativa versionados; falta release académico final. |
| R06 | Cumplido para Fase 5 | CI `49200810006` y CD `49201179826` verdes; atestación, gate y despliegue por digest ejecutados. |
| R09–R13 | Pendiente | Fase 6 define observabilidad, Evidently y retención; Fase 7 cierra modelo/entrega. |

## Avance verificado en Fase 6 — despliegue controlado parcial

| Requisito | Estado | Evidencia verificada |
|---|---|---|
| R09 | Parcial | Captura minimizada, Prometheus/Grafana local, Storage Queue/Blob y RBAC de mínimo privilegio creados. Falta alojamiento independiente 24/7 de Prometheus/Grafana y evidencia remota final. |
| R10 | Parcial | Baseline, Job aislado y Evidently 0.7.23 validados en Linux. El Job en ACA estándar ejecutó correctamente el 19-dic (`84yax42`), cargó el baseline y aplicó `insufficient_data` para una cola vacía. Falta reporte Evidently sobre ventana con eventos reales, Queue→Blob y drift de producción. |
| R06 | Cumplido para el Job | CI `50491682988` reconstruyó, reescaneó, generó SBOM/VEX y atestó el digest del Job; CD manual OIDC `50492826961` actualizó sólo ese componente. API y Job tienen workflows independientes. |
| R08 | Se conserva | La API Fase 5 continúa saludable, con digest inmutable y escala 0–1; la fundación de monitoreo no la modificó. |

## Addendum: durable capture in Azure — 20 December 2026

| Requisito | Estado | Evidencia verificada y límite |
| --- | --- | --- |
| R08 | Cumplido | CD manual independiente [50563006527](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/runs/50563006527) promovió el digest API atestado, conservó el champion y validó `/predict`, `/health`, `/ready`, `/metrics` y `/monitor`. |
| R09 | Parcial | La API captura eventos minimizados hacia Queue con una identidad asignada por usuario de mínimo privilegio. Prometheus/Grafana permanecen locales; no se afirma alojamiento continuo. |
| R10 | Parcial con tramo durable real | El Job Manual `fdmlop-monitoring-job-2ly7lh2` persistió 33/33 eventos Queue→Blob y produjo un reporte de muestra insuficiente. Faltan ventana >=1,000, drift controlado, duplicados, mensajes inválidos y recuperación real. |

## Addendum: corrected windows and isolated test plan — 20 December 2026

| Requisito | Estado | Evidencia verificada y límite |
| --- | --- | --- |
| R09 | Parcial | Captura durable y métricas de plataforma están activas. Prometheus/Grafana permanentes no están aprovisionados; se mantiene la evidencia local y no se declara observabilidad 24/7. |
| R10 | Parcial con Evidently Azure | Una ejecución Manual de 74 s procesó los 1,000 eventos ya persistidos y completó Evidently. La corrección local `monitoring-window-policy/v1` fija ventanas UTC de siete días y manifiestos reproducibles; aún no se publicó ni desplegó. Drift/fallos sintéticos quedan bloqueados hasta crear el plano aislado autorizado conceptualmente. |
| R06 | Cumplido para artefacto; pendiente para cambio local | La promoción Build once, deploy many del Job pasó en CI `50578591715`. Los cambios actuales son locales, no publicados, sin imagen nueva ni modificación de excepciones. |
| R08 | Se conserva | API, champion, contrato y Job operativo no fueron cambiados por el diseño de aislamiento ni por la corrección local de ventanas. |
