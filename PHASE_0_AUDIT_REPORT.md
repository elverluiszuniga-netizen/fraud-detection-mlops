# Fase 0 · Auditoría del proyecto, champion y entorno

Fecha de corte: 28 de noviembre de 2026 (Lima). El directorio de destino coincidió con el solicitado y estaba vacío, incluida la búsqueda de elementos ocultos. El directorio anterior se leyó directamente sin cambiar su configuración. No se accedió a `credit-risk-ml`. Esta fase documenta observaciones y propuestas.

## Fuentes del curso

- `../Proyecto Final - Curso MLE4.pdf`, pp. 1–3, define la clasificación, el artefacto en `app/`, GitHub y links de despliegue, IaC, README, monitoreo, MLflow, PaySim, corte 400/401 y versión 1.0.0. El anexo, pp. 4–5, contiene el diccionario y sugerencias de features. La figura de p. 2 ilustra una carpeta de monitoreo.
- `../requisitos del proyecto.txt` amplía la estructura y especifica Ruff, Pytest, Docker, registro público, POST HTTPS, endpoints, puertos, Grafana, Evidently y Model Card. Las divergencias y la evidencia de cada requisito están en [PROJECT_REQUIREMENTS_MATRIX.md](PROJECT_REQUIREMENTS_MATRIX.md).
- Presentaciones locales `Clase 3y4 MLE4.pdf` p. 9 (Git, Python, Actions y Docker), `Clase 5 MLE4.pdf` pp. 7–8 (Jenkins y Random Forest), `Clase 6y7 MLE4.pdf` pp. 3–17 (contenedor, registro, automatización y arquitectura de ejemplo); se inventariaron también las clases 1y2, 8y9 y 10. Los laboratorios ilustran opciones. Los cinco notebooks relevantes encontrados están en el proyecto previo, no en el árbol de materiales del módulo IV. `Descargas/### 20.1 Arquitectura propuesta.txt` aporta un caso ilustrativo de Pricing con WoE y escenarios, sin valor de rúbrica. No se ejecutaron scripts de descarga ni notebooks.

## Inventario y procedencia del proyecto anterior

Las rutas de esta sección son relativas a `M3/fraud-detection-ml-monitoring`. La copia local tiene HEAD simbólico en `development` y la referencia contiene `806f24b4ebe414e4dc39590057d46ca351feba08`. Git rechazó el repositorio local por propiedad de otro SID. Se leyeron archivos y referencias directamente, sin desactivar la protección ni cambiar configuración. No se confirmó el estado del índice ni se encontró una referencia local para `v1.0.0`. Las notas locales de release son un borrador y el informe de publicación inicial precede al release informado. La consulta pública al release y DagsHub no devolvió acceso verificable en esta sesión. Queda pendiente comprobar de forma anónima la relación entre la etiqueta pública, el SHA informado `037a50106f0f1019889e0208d5b88341efde14f3` y el binario. [Release informado](https://github.com/elverluiszuniga-netizen/fraud-detection-ml-monitoring/releases/tag/v1.0.0).

- `models/XGBoost.ubj`, 77 796 bytes, formato nativo UBJ, SHA-256 `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4`. Coincide con `models/manifest.json`, `artifacts/production_monitoring_freeze.json` y el archivo homónimo del run local. `src/fraud_detection/features.py` coincide con el hash congelado `73badebaa186e2fc323fd6c46de784b5002c380dca7ac360a70f7a9a32c0f28a`. En el manifiesto constan 148 estimadores configurados, 44 rondas almacenadas y 24 efectivas; el freeze registra versión nativa 3.4.1 y objetivo `binary:logistic`. Una carga local de solo lectura con XGBoost 3.4.1 confirmó best_iteration=23, 44 rondas y feature_names=None. El orden se debe validar contra el manifiesto y el transformador. La evaluación ejecuta `XGBClassifier.predict_proba(X)[:, 1]`; el criterio es `score >= 0.5`. Una llamada directa al Booster debe limitar explícitamente a `iteration_range=(0, 24)`.
- `mlruns/mlflow.db`: SQLite consultado en modo lectura e inmutable, 31 runs FINISHED. Champion local `1d353308f1e3427094a221667f3da9de` → remoto `2adae7bc49f14c12a24fb18c2c87b60a`, según `PHASE_7B_DAGSHUB_RUN_MAPPING.json`. El informe homónimo documenta la transferencia y la validación histórica de 145 artifacts saneados. El README describe el estado previo a esa transferencia. [Run remoto informado](https://dagshub.com/elverl/fraud-detection-ml-monitoring.mlflow/#/experiments/0/runs/2adae7bc49f14c12a24fb18c2c87b60a).
- `data/dataset_manifest.json` registra 6 362 620 filas, 11 columnas, 493 534 783 bytes, SHA-256 `16910f90577b0d981bf8ff289714510bb89bc71bff7d3f220f024e287e4eea6b` y CC BY-SA 4.0. No se recalculó el hash del CSV. Confirmar atribución y términos para muestras derivadas antes de publicarlas. Sin LICENSE/COPYING en la raíz anterior, verificar autorización del titular para redistribuir código y modelo, especialmente al construir una plantilla pública. [PaySim](https://www.kaggle.com/datasets/ealaxi/paysim1).
- README y notas reportan, para el bloque temporal simulado Production, 575 590 transacciones y 3 736 positivos: AP/PR-AUC 0.999881770, ROC-AUC 0.999999026, precisión 1.0, recall 0.996520343, TP 3 723, FP 0, FN 13. Son resultados retrospectivos reportados, no mediciones de un servicio activo ni estimaciones de calidad bancaria.
- Cinco notebooks (preprocesamiento, entrenamiento, optimización, interpretabilidad y monitoreo); cinco vistas en `app/main.py` (resumen, desempeño, drift, scores y casos); cinco HTML en `reports/monitoring/` (data drift, prediction drift, performance y dos Evidently). Se observaron siete módulos de pruebas. Los 59 tests aprobados son evidencia histórica de `PHASE_7A_REMEDIATION_REPORT.md` y `PHASE_7B_GITHUB_PUBLICATION_REPORT.md`. No se volvió a ejecutar la suite anterior.

## Contrato observado y paridad propuesta

Entrada raw mínima: `step`, `amount`, `oldbalanceOrg`, `oldbalanceDest`, `nameDest`, `type`. Orden exacto del tensor y del catálogo:

| Orden | Feature | Transformación observada |
|---:|---|---|
| 1 | step | Hora de simulación; el split exige entero ≥ 1 |
| 2 | amount | Monto previo |
| 3 | oldbalanceOrg | Saldo previo de origen |
| 4 | oldbalanceDest | Saldo previo de destino; preservar semántica del cero de PaySim |
| 5 | amount_to_oldbalanceOrg | Monto/saldo origen, con cero si saldo origen es cero |
| 6 | orig_balance_zero | Saldo origen igual a cero |
| 7 | orig_balance_emptied | Saldo origen positivo y diferencia absoluta monto–saldo ≤ 0.01 |
| 8 | dest_is_merchant | Prefijo literal `M` en nameDest; nulo produce 0 |
| 9 | type_CASH_IN | Coincidencia exacta |
| 10 | type_CASH_OUT | Coincidencia exacta |
| 11 | type_DEBIT | Coincidencia exacta |
| 12 | type_PAYMENT | Coincidencia exacta |
| 13 | type_TRANSFER | Coincidencia exacta |
| 14 | type_UNKNOWN | Complemento de las categorías conocidas, incluido nulo |

`engineer_features` convierte las cuatro bases a float64, exige finitud y no negatividad, produce indicadores uint8 y rechaza resultados derivados no finitos. La ruta de Production en scripts/run_monitoring.py convierte explícitamente la matriz ordenada a float32. Verificar también finitud tras el cast para detectar desbordamiento. Validar JSON estricto, rango y desbordamiento, tipos de texto y campos extra; documentar separación entre rechazos HTTP y semántica original de unknown/null. No imputar saldos ausentes con cero. Las categorías del archivo original llevan guion bajo y distinguen mayúsculas.

El modelo principal usa solo datos disponibles antes del evento. Se excluyen etiqueta, flags, identificadores salvo el prefijo de comercio y los saldos posteriores. Las features post-evento de revisión usan un camino explícito. Revisar disponibilidad real y significado de `step` y saldos, sesgo de simulación, la regla de vaciado y proxies de comportamiento. El corte temporal reduce fuga cronológica; el desempeño casi perfecto requiere validación externa antes de tomar decisiones reales.

Generar fixtures de entrada y salida con el código original y el runtime fijado, preservando el origen de cada fila. Comparar nombres y orden, indicadores con igualdad, ratios con tolerancia ligada al dtype, y score original contra CLI y POST en Windows/Linux CPU. Proponer `atol=1e-7`, `rtol=0` inicialmente para scores en [0,1] (orden de una unidad de redondeo float32 a escala 1), y ajustar solo con discrepancias cuantificadas. Exigir igualdad de decisiones incluso dentro de esa tolerancia. Cubrir todos los tipos, unknown/nulo, monto y saldo cero, prefijo M, tolerancia monetaria, números no finitos y mayores que el rango del dtype, faltantes y payload extra. Usar filas históricas adyacentes a 0.5 de ambos lados si están disponibles y prueba unitaria con 0.5 exacto y sus flotantes vecinos. Un test debe demostrar por qué usar las 44 rondas no representa el camino histórico. Verificar hash, metadata, configuración y smoke de carga; ningún paso requiere entrenamiento.

## Disposición de componentes

| Destino | Componentes y evidencia |
|---|---|
| Directo, sujeto a autorización de reutilización | UBJ, manifiesto y linaje, catálogo de features, métricas históricas contextualizadas y enlaces MLflow existentes |
| Con adaptación | `features.py`, `validation.py`, `splitting.py`, `metrics.py`, `paths.py`; `scripts/run_baselines.py` y `run_optimization.py` como fuente del futuro entrenamiento separado; `scripts/run_monitoring.py` y `monitoring.py` para replay y Evidently; pruebas de modelo, esquema y monitoreo con fixtures pequeñas |
| Nuevo | CLI de scoring autónomo, API, esquema HTTP, checks de salud, baseline compacto compatible con Evidently, seguridad, métricas operativas, CI/CD, Docker, Grafana y runbook |
| Fuera de alcance | Copiar CSV completo, arrays de training/validation, exportar stores completos, integrar Streamlit, notebooks, Optuna en serving, SHAP en cada request o HTML históricos como evidencia nueva |

Referencia histórica: unión Train (1–320) + Validation (321–400), Production `step >= 401` y ventanas históricas de 72 h desde 401. `production_monitoring_freeze.json` conserva bins, semilla 42, 25 000 filas para Evidently y umbrales de revisión. Los insumos compactos nuevos deben generarse y registrar su hash, esquema y política de muestreo. El JSON de freeze aporta metadata y bins, pero Evidently necesita dos datasets compatibles.

## Entorno local observado

| Componente | Estado |
|---|---|
| Python | PATH operativo 3.10.0, pip 26.2.1; launcher `py -0p` sin registros. Venv previo 3.14.5 operativo para consultar versión. Sin venv nuevo |
| Dependencias previas | Metadata instalada: XGBoost 3.4.1, NumPy 2.5.3, pandas 3.0.6, Evidently 0.7.23, MLflow 3.16.1, Optuna 5.0.0 y Pytest 9.1.1. `uv.lock` contiene ramas distintas por plataforma/Python |
| Herramientas | uv 0.11.16, Git 2.43.0.windows.1, gh 2.102.0, VS Code en PATH, pypdf y PyMuPDF disponibles. Conda y pdftotext no aparecieron en PATH |
| Docker | Desktop 4.75.0.227598 y Compose v5.1.3 instalados. CLI 29.5.2 y contexto desktop-linux. Engine inaccesible por ausencia de la tubería del daemon |
| WSL | Ejecutable presente; enumeración denegada (E_ACCESSDENIED). Distribuciones, versión de ejecución y backend por verificar en sesión del propietario |
| Capacidad | Aproximadamente 15.77 GiB RAM total, 2.61 GiB disponibles en la muestra y 178.35 GiB libres en D:. Priorizar ejecución por lotes y medir memoria con Docker activo |
| Puertos | netstat sin coincidencias TCP para 8000, 9090, 3000 y 5000 en la muestra. Revalidar bind/reservas al iniciar procesos |
| Cuentas | Identidades esperadas GitHub `elverluiszuniga-netizen` y DagsHub `elverl` según solicitud y enlaces. Autenticación local, permisos y acceso efectivo sin confirmar; no se leyó almacenamiento de credenciales |

Las comprobaciones locales pendientes son validar Docker/WSL en una sesión habilitada, probar los wheels Linux y revalidar recursos. DagsHub, release y las condiciones de publicación siguen abiertos. La [propuesta](ARCHITECTURE_PROPOSAL.md) contiene costos y despliegue. La [matriz](PROJECT_REQUIREMENTS_MATRIX.md) concentra las consultas al docente.
