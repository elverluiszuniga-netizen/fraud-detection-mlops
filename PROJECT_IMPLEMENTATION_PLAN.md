# Plan de implementación

Meta interna: viernes 11 de diciembre de 2026 (Lima). Fases 0–7 prioritarias. Esfuerzo estimado en horas efectivas de trabajo, sin tiempos de espera de aprobación. Hitos tentativos con capacidad de 4–6 horas efectivas diarias. La confirmación docente y la disponibilidad del propietario condicionan el camino crítico. Los archivos posteriores son propuestas.

| Fase | Objetivo, alcance y actividades | Archivos previstos | Dependencias e intervención humana | Criterio, pruebas y evidencia | Riesgo y esfuerzo |
|---|---|---|---|---|---|
| 0 · Auditoría | Contrastar enunciado, modelo, entorno y stack. Definir arquitectura, normas, riesgos, plan y trazabilidad | Los seis Markdown de esta entrega | Lectura del curso y del M3; propietario decide arquitectura | Verificar SHA, metadata, entorno, fuentes y matriz; revisión de seis entregables | Acceso remoto sin verificar y discrepancias de rúbrica; 4–6 h |
| 1 · Ingeniería y empaquetado | Crear esqueleto mínimo, versionar entorno, revisar licencia, empaquetar UBJ y metadata, portar preprocesamiento y ofrecer entrenador fuera de serving con directorio de salida independiente y opt-in | `app/fraud`, `app/artifacts`, `pyproject.toml`, `.python-version`, `uv.lock`, `requirements.txt`, `tests`, bitácora didáctica | Aprobación F0, decisión UBJ y autorización de reutilización; propietario verifica Docker/WSL y acceso cuando corresponda | Sync congelado, Ruff, carga/hash y tests de features/CLI train con ayuda o fixture independiente autorizado; no sustituir ni entrenar el champion; guardar comandos y hashes | Wheels, formato académico y licencia; 6–9 h |
| 2 · API e inferencia | Implementar predictor y CLI, API REST, health, errores, seguridad, configuración y logging | `app/main.py`, `app/core`, `app/fraud`, `tests`, `.env.example` | F1 y esquema acordado; propietario reproduce llamadas | Paridad local y salida CLI/POST, JSON inválido, ubicación de metadata, readiness y límites; OpenAPI y respuesta demostrable | Cast, límites y frontera de threshold; 6–8 h |
| 3 · Docker e integración | Crear imagen reproducible y smoke, probar usuario y señales, medir recursos | `environment_setup/Dockerfile`, `.dockerignore`, `docker-compose.yml`, `tests` | F2 y Engine Linux operativo o runner autorizado; propietario inicia Docker si procede | Build limpio, arranque sin red para inferencia, paridad Linux, smoke y mediciones de RSS/latencia | WSL, memoria y dependencias nativas; 4–6 h |
| 4 · CI/CD y registro | Configurar workflow, checks obligatorios, build y publicación de misma imagen validada | `.github/workflows/test_and_build.yml`, docs de promoción | F3; autorización de repo/remoto, commits, publicación y visibilidad; propietario confirma permisos/quota | PR verde y prueba negativa bloqueada, digest ligado al SHA, pull anónimo desde entorno limpio. Guardar URLs reales de runs | Permisos de paquete y cambios en acciones; 4–6 h |
| 5 · Cloud | Aprovisionar servicio autorizado y automatizar hook por digest, readiness, smoke y rollback | `environment_setup/cloud_environment.json`, workflow, runbook | F4; propietario aprueba plataforma, cuenta, secretos, condiciones y presupuesto | HTTPS externo con POST, digest desplegado, mediciones de arranque y ensayo de rollback, registro de promoción | Free spin-down, RAM, política de acceso y retardo asincrónico; 4–6 h |
| 6 · Monitoreo | Instrumentar API, Prometheus/Grafana persistentes, generar baseline y reporte Evidently reproducibles, distinguir replay y tráfico real | `monitoring`, `observability`, `prometheus.yml`, Compose, API y pruebas | F2–5, visto bueno sobre ubicación, muestreo, retención y permisos de acceso | Scrape y gráficos CPU/RAM del proceso remoto, latencia y requests luego de tráfico generado; prueba de persistencia, report antes/después y control de mínimos de muestra | Falta de etiquetas, cuotas y límite de memoria; 7–10 h |
| 7 · Entrega | Cerrar matriz, README, Model Card, revisión de secretos/licencias, evidencia, release y congelación | `README.md`, `MODEL_CARD.md`, `docs`, release y evidencias aprobadas | F1–6, confirmación docente de fecha/canales; propietario autoriza release y envío | Comprobación externa anónima, reproducción rápida, evidencia de checks/Grafana/Evidently y recibo de envío con SHA final | Disponibilidad del endpoint y ambigüedad de fecha; 4–6 h |
| 8 · Prueba de reutilización | Incorporar en rama o repo autorizado un modelo pequeño de Pricing independiente; medir cambios y extraer plantilla si procede | Adaptador de prueba, docs de sustitución y plantilla futura | F7; permiso para rama/repo y, si corresponde, entrenar modelo de demostración | Infraestructura común supera suite bajo ambos modelos; checklist de archivos, reproducciones limpias y lecciones | Generalización prematura y licencia; 5–8 h |
| 9 · Manual | Consolidar guía de ejecución, troubleshooting y adaptación Credit Scoring/Pricing | `docs/learning` | F8; propietario realiza práctica guiada | Desde entorno limpio repite inferencia, deploy simulado/local y monitoreo; recetas enlazadas a comandos existentes | Desalineación con la versión entregada; 4–6 h |

## Calendario y camino crítico

- Hasta 30 de noviembre: revisión F0, resolver consultas al docente y verificar disponibilidad de entorno. F1–2 entre 1 y 3 de diciembre.
- Del 4 al 6: Docker, workflows, registro y preparación del servicio. Resolver autorizaciones antes de que bloqueen F4–5.
- Del 7 al 9: deploy y monitoreo. Adelantar instrumentación, baseline y dashboards locales tras estabilizar el contrato para absorber demoras del despliegue.
- Días 10–11: pruebas externas, documentación, evidencia, reproducibilidad y entrega según confirmación docente. Reservar margen para fallas de Docker, verificación de DagsHub y arranque en frío. F8–9 después de la entrega.
- Fases 1–7 estimadas en 35–51 horas efectivas. Ajustar el calendario tras validar disponibilidad. Conservar alcance obligatorio ante retrasos y posponer la extracción de plantilla.

## Próxima fase tras aprobación

1. Confirmar ubicación y aceptación del UBJ y baseline, procedencia pública y autorización de reutilización.
2. Aislar entorno candidato con lock, export bloqueado y prueba de load CPU del modelo. Resolver wheels y runtime en Windows/Linux antes de fijar.
3. Portar contrato de features con fixtures, preservar exactitud de metadata, preparar interfaz CLI de entrenamiento opt-in con outputs aislados y dejar prueba de que no afecta el champion.
4. Documentar comandos reproducibles, mapa de archivos y troubleshooting inicial. Cerrar F1 con comprobación de hashes, lint, pruebas y lectura de contrato. La creación de remotos, commits, publicación y gasto se gestiona cuando se autorice el alcance aplicable.

## Estado tras Fase 4 y siguiente autorización (histórico)

Fases 1–4 están cerradas. Fase 4 dejó una imagen pública por digest, SBOM,
atestación, escaneo Trivy, VEX verificable, excepciones individuales con
expiración y monitoreo semanal. La cadena pública vulnerable anterior fue
retirada tras auditoría y autorización explícita.

La Fase 5 está en preparación (40 %), no en despliegue. Su diseño Azure prioriza
Container Apps Consumption y se documenta en `PHASE_5_AZURE_DESIGN.md` y
`docs/proposals/phase_5_cloud_deployment.md`. La suscripción Students activa,
rol Owner, regiones candidatas y proveedores se revisaron en sólo lectura;
`Microsoft.App` y `Microsoft.ManagedIdentity` permanecen sin registrar. Tras
autorización: confirmar límite de gasto/capacidad, crear presupuesto, registrar
sólo los proveedores necesarios, crear identidad OIDC de mínimo privilegio,
desplegar digest atestado sin tráfico,
ejecutar smoke/paridad, promover gradualmente, medir coste/arranque y ensayar
rollback. Ningún recurso, contrato ni facturación cloud se inicia sin
autorización humana.

## Estado tras Fase 5

Fase 5 está cerrada. La API se desplegó en Azure Container Apps Consumption en
Brazil South con escala 0–1, 0.5 vCPU/1 GiB, presupuesto USD 5, OIDC de mínimo
privilegio y CD por digest atestado. Se ejecutaron validaciones HTTPS, paridad,
protección de métricas, límite 413, métricas de plataforma, escala a cero, cold
start y rollback a un digest seguro. La Fase 6 sigue bloqueada hasta una
autorización separada para datos reales minimizados, almacenamiento, Evidently y
observabilidad persistente.

## Estado de Fase 6 — despliegue controlado en curso

La fundación aprobada se creó el 14 de diciembre de 2026: Storage GPv2 LRS,
Queue, dos contenedores, lifecycle, dos managed identities y RBAC de datos
mínimo. El what-if no mostró eliminaciones ni reemplazos; las cuatro
asignaciones RBAC fueron dependencias no analizables hasta crear las
identidades y se verificaron después. El CI `49352708851` publicó, reescaneó y
atestó los dos digests de `29336ab`. El intento de creación del Job manual no
creó recursos: ARM lo rechazó con `ExpressEnvironmentResourceNotSupported`
porque `fdmlop-aca-env` es Express. El siguiente hito requiere autorización
para una alternativa compatible (por ejemplo, un entorno ACA estándar
adicional); no se actualiza la API ni se activa el deploy por push mientras
tanto.

## Acompañamiento didáctico

Por fase, mantener una guía breve con propósito, archivo de entrada, flujo de datos, comandos manuales, salida esperada, diagnóstico de fallos reales y prueba de cierre. Vincular desde README y registrar decisiones de formato, umbral, despliegue y almacenamiento en `docs/decisions`. Las guías de adaptación cubrirán entradas conocidas al decidir, transformadores congelados, test de paridad, métricas, baseline y retorno del adaptador. Etiquetar documentación de diseño como propuesta y actualizar el tutorial al mismo tiempo que se verifica el componente real.
