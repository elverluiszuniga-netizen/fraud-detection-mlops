# Propuesta de arquitectura

## Mínimo académico recomendado

FastAPI y Uvicorn sirven un XGBoost nativo en una imagen OCI Linux amd64. GitHub Actions valida, publica en GHCR y solicita a Render el deploy del digest aprobado. Prometheus y Grafana en Compose observan la URL Cloud desde el equipo del propietario. Un proceso separado produce el reporte Evidently a partir del replay de una muestra de PaySim. MLflow/DagsHub conserva linaje histórico. Confirmar con el docente la disponibilidad de monitoreo que espera.

```mermaid
flowchart LR
  Git[GitHub] --> CI[Ruff, Pytest y smoke de imagen]
  CI --> GHCR[GHCR por digest]
  CI -->|Hook con digest| API[API HTTPS en Render]
  GHCR --> API
  Cliente -->|POST /predict| API
  API --> Modelo[UBJ y manifiesto]
  Prom[Prometheus 9090] -->|Scrape HTTPS /metrics| API
  Graf[Grafana 3000] --> Prom
  Replay[Muestra PaySim y baseline] --> Drift[Evidently en lote]
  Drift -->|Reporte versionado| API
  Modelo -.-> MLflow[MLflow y DagsHub históricos]
```

### Contrato, seguridad y operación

- `POST /predict` recibe una transacción con el esquema raw de la auditoría. Responde con `score`, `prediction`, `model_version`, `request_id` y umbral 0.5. Score en [0,1], clase binaria, sin prometer calibración. Definir política explícita para categorías desconocidas y otros inválidos. HTTP 422 para validación, 413 por tamaño, 429 por cuota, 503 para falta de disponibilidad. No reflejar valores sensibles en errores. Publicar contrato OpenAPI y ejemplos sintéticos.
- `/health` señala proceso vivo y `/ready` carga, hash y contrato del artefacto validados. Startup carga una sola instancia, con una configuración por ambiente, rutas explícitas y secretos por inyección. Serving sin persistencia local ni dependencia directa de MLflow. Versiones trazables por SHA de código, digest OCI, SHA del modelo, manifiesto y baseline.
- HTTPS gestionado por Render. Ruta docente accesible con contrato de acceso acordado, credencial de demo si se admite. Separar token de scraping de la autorización administrativa de `/monitor`. `/monitor` lee el último resultado precomputado y su procedencia; devolver estado explícito cuando falte o esté vencido. Montar el HTML en modo lectura o copiar un reporte de replay ya revisado a la imagen de evidencia mediante el mismo flujo de CI. No generar análisis pesado por petición. Limitar cuerpo, concurrencia, tiempo y cuotas. Probar respuestas sin exposición de datos o secretos.
- Logging JSON con timestamp, nivel, ruta normalizada, estado, duración, versión y request ID aleatorio. Evitar requests, nombres, saldos, tokens, IPs en dashboards y IDs como labels de Prometheus. Definir política de retención y purga antes de captar muestras de tráfico. Docker con usuario sin privilegios y contexto de build que excluya datos y credenciales.

### Publicación, verificación y rollback

Validar PRs sin secretos. Sobre el commit aprobado de `main`, construir y probar la imagen antes de publicar, con el mismo contenido verificado por digest y tags legibles de commit y release. Publicar con permisos de escritura limitados al job de release. Habilitar visibilidad pública de GHCR y probar pull anónimo. Serializar promoción, disparar el hook Render con `imgURL` codificado apuntando al digest exacto, verificar resultado del deploy y hacer smoke de readiness, versión y POST con fixture. Aceptación del hook indica inicio, no disponibilidad. Guardar digest previo y evidencia de rollback por redeploy del digest anterior. Si se elige Docker Hub cambia registry y autenticación del workflow. Si se elige Azure App Service cambia el job de CD, identidad, health y red. [GHCR](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) · [Imágenes en Render](https://render.com/docs/deploying-an-image) · [Deploy hooks](https://render.com/docs/deploy-hooks).

### Observabilidad y gobernanza

- Contador por método, ruta y status, histograma de latencia y tasas de error. Graficar CPU del proceso como tasa de `process_cpu_seconds_total` y RAM RSS en bytes del proceso Cloud. Medir consumo del contenedor mediante métricas de proveedor o cgroups cuando estén disponibles y contrastar con el panel de Render; etiquetar el alcance. Las métricas de Docker local describen la estación local. Empezar con un worker y calibrar bajo tráfico de prueba. Alertas de indisponibilidad, tasa de error, p95 y memoria con umbrales establecidos tras medir y ventanas que eviten alarmas con poco volumen.
- Compose con volúmenes para TSDB y estado Grafana, provisionamiento de datasource e histogramas. El muestreo ocurre mientras el equipo está encendido. Si se requiere continuidad, ubicar ambos en host persistente con autenticación y backups o contratar servicios de métricas administrados previa aprobación. Evaluar tráfico, disco, retención y disponibilidad antes de elegir. El scrape periódico cuenta como tráfico de entrada y puede sostener el servicio Free activo, consumiendo cuota.
- Drift en lote con Evidently 0.7.23. Baseline compacto determinista de `step <= 400` con hash, esquema, método, fecha, semilla y versión del modelo, de tamaño calibrado desde la referencia histórica de 25 000 filas. Replay de `step >= 401` por ventanas históricas de 72 h con etiquetas de simulación. Monitoreo online inicial es operativo. Para drift con tráfico real autorizado, usar filas derivadas minimizadas, ventana por tiempo de llegada, tamaño mínimo calibrado, contadores de faltantes y retención corta. Excluir `step` de alertas por separación estructural y separar drift de score del drift de features. En fases con etiquetas observadas unir por ID protegido, reportar cobertura, rezago, volumen positivo, AP, precisión y recall. Con replay, las etiquetas y métricas siguen siendo históricas. Drift de distribución no establece concept drift. [Evidently](https://docs.evidentlyai.com/metrics/preset_data_drift).
- Model Card: uso académico, límites de generalización y de calibración, costos de error, procedencia, cutoff y contexto de métricas históricas. PaySim es sintético y carece de atributos de grupo apropiados para evaluar equidad. Diagnósticos por tipo de transacción son análisis de comportamiento del modelo.

## Arquitectura reutilizable

Una función de composición conecta contrato, ciclo de vida y predictor. Interfaz inicial `predict(validated_input) -> Prediction`, con carga resuelta al iniciar la aplicación y metadata adjunta al predictor. El adaptador de fraude valida semántica de negocio, construye features, carga UBJ y decide la clase. La fábrica FastAPI, configuración, health, logging, errores, límites, instrumentación, Docker y pruebas de infraestructura se comparten. El contrato Pydantic concreto, reglas, respuesta, baseline, métricas de negocio y estrategia de validación pertenecen al caso de uso. Una interfaz Python o protocolo pequeño basta al probar sustitución.

| Portabilidad | Qué permanece y qué cambia |
|---|---|
| GitHub / GHCR | OCI, comandos Ruff/Pytest y smoke quedan. En otro CI se traducen triggers, checks, credenciales y permisos. Ante otro registry cambian URI, auth y retención |
| Render | La API conserva PORT, imagen, rutas y contrato. En AWS ECS, Azure App Service, GCP Cloud Run o infraestructura privada se adaptan promoción, rollback, TLS/ingress, auth, health, red, telemetría, cuotas y secretos |
| DagsHub | Mantener metadata portable y URI configurable. En otro MLflow se migran IDs, tracking URI, backend de artifacts, ACL y credenciales. Inference funciona offline |
| Monitoreo | Métricas Prometheus y dashboards portables. Cambian descubrimiento, auth, almacenamiento y métricas de contenedor del proveedor |

Prueba Fase 8 con una regresión lineal de Pricing sobre datos sintéticos que produce precio estimado, sin threshold. Cambiar contrato y adaptador, fixture, artifact, baseline y métricas de negocio. Exigir los mismos smoke tests de health, errores, instrumentación, build y promoción por digest sin bifurcar el núcleo. Registrar archivos cambiados y fricción. Extraer `mlops-reference-architecture` cuando dos casos funcionen con el mismo núcleo y se confirme la licencia. La futura guía de Credit Scoring explicará tomar transformaciones de train, versionar parámetros y validar paridad y calibración.

## Extensiones para un entorno regulado

Acceso privado e identidad corporativa, cifrado y claves administradas, clasificación y retención de datos, trazas auditables con acceso restringido, revisión de sesgos y validación independiente, revisión humana de decisiones, resiliencia, backups, controles de cambios, seguridad de supply chain y SLO. No hay fundamento de carga u operación para exigir Kubernetes, Terraform o Feature Store en el alcance académico.

## Estructura futura

```text
.github/workflows/test_and_build.yml
environment_setup/{Dockerfile, cloud_environment.json}
app/{main.py, core/, fraud/, artifacts/}
app/fraud/{features.py, schemas.py, predictor.py, train.py, predict.py}
monitoring/{report.py, baseline/}
observability/grafana/
tests/
docs/{learning/, decisions/}
prometheus.yml
docker-compose.yml
pyproject.toml
uv.lock
requirements.txt
.env.example
MODEL_CARD.md
README.md
AGENTS.md
```

Usar `app/` para respetar el PDF y evitar capas paralelas `src/models` y `src/features`. Mantener la configuración de nube revisable, con manifiesto del proveedor o descriptor local y pasos reproducibles según soporte de servicios image-backed. El baseline queda en monitoreo sujeto a confirmación del docente. Crear directorios al añadir el primer componente. Los ejemplos HTTP caben inicialmente en README.

## Stack y costos

| Componente | Criterio de selección para implementación |
|---|---|
| Python, XGBoost, NumPy y pandas | Candidatos 3.14.5 / 3.4.1 / 2.5.3 / 3.0.6 por coincidencia histórica. Verificar wheel Linux, glibc/OpenMP, CPU, ABI, memoria y paridad. Usar base slim glibc fijada por digest. Si faltan wheels para nuevas dependencias, evaluar Python 3.13 con XGBoost 3.4.1 y repetir paridad antes de decidir. [XGBoost Model IO](https://xgboost.readthedocs.io/en/stable/tutorials/saving_model.html) |
| FastAPI, Pydantic, Uvicorn | FastAPI por contrato OpenAPI, Pydantic v2 por validación explícita y Uvicorn mínimo por ASGI. Fijar versiones tras resolución conjunta, probar rutas, serialización y compatibilidad Linux con Python elegido |
| uv, Ruff, Pytest | uv 0.11.16 disponible, bloqueo de dependencias y exportación de requirements. Ruff fijado tras probar en Windows/Linux. Pytest 9.1.1 candidato por antecedente. Mantener grupos dev/monitoring/train separados de serving |
| Docker y Compose | Versiones locales inventariadas, Engine pendiente. CI valida imagen Linux; Compose proporciona integración operativa con volúmenes |
| Prometheus, Grafana, Evidently | Fijar imágenes por versión/digest al probar dashboards, histograma, persistencia y costo de memoria. Evidently 0.7.23 candidato histórico, ejecutar fuera del API |
| MLflow y DagsHub | MLflow 3.16.1 para compatibilidad histórica y validación de artifacts. DagsHub enlazado como proveedor de tracking. Evitar SDK y credenciales en serving |
| Actions, GHCR y Render | Actions aplica gates; GHCR permite pull público; Render admite imagen por digest y TLS. Verificar cuotas efectivas y recursos al preparar release |

Render publica Free USD 0 y 512 MB, con suspensión tras 15 min sin tráfico, arranque cercano a 1 min, sin persistencia local y 750 horas mensuales compartidas. El plan de USD 7/mes también tiene 512 MB y elimina el spin-down por inactividad. Para RAM mayor figura USD 25/mes con 2 GiB según tabla de plan (2 GB en su presentación comercial). Precios de lista sin aprovisionamiento. Para la demo, medir cold start, RSS pico, latencia y concurrencia antes de comprometer plan. Quedan pendientes límites de cuenta, uso y retención de GitHub/GHCR, cuota de DagsHub, disco y tráfico e impuestos aplicables y costos de monitoreo continuo. Requerir autorización explícita antes de asumir costo o crear servicios. [Precios publicados](https://render.com/pricing?sid=fd383399-34c2-4faf-9a0e-f6893ade3d1a) · [Límites Free](https://render.com/docs/free).
