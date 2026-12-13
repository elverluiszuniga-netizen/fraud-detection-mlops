# Fase 1: implementación y paridad local

Fecha de corte: 12 de diciembre de 2026, Lima. La validación final retomó los archivos parciales encontrados en el directorio de proyecto.

## Resultado

Se construyó el fundamento local de serving sin implementar una API. Python 3.14.5 fue seleccionado por coincidir con el entorno histórico y por la disponibilidad oficial de wheels XGBoost 3.4.1 para Windows amd64 y Linux manylinux 2.28 amd64. La resolución se restringe a esas plataformas. La ejecución efectiva Linux sigue pendiente de la Fase 3.

El entorno aislado contiene NumPy 2.5.3, pandas 3.0.6, scikit-learn 1.8.0 y XGBoost 3.4.1. scikit-learn es necesario porque el artifact se carga mediante `XGBClassifier`. Pytest 9.1.1 y Ruff 0.15.12 están en el grupo de desarrollo. MLflow, Evidently y Optuna quedaron fuera del runtime. `uv sync --frozen --all-groups` validó 19 paquetes bloqueados. `requirements.txt` fue exportado desde el lock sin las herramientas de desarrollo.

## Champion y paridad

`app/artifacts/XGBoost.ubj` tiene SHA-256 `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4`, igual al origen y al manifiesto. El artefacto conserva formato UBJ, objetivo `binary:logistic`, 14 features, 44 rondas guardadas, `best_iteration=23`, 24 rondas efectivas y threshold 0.5. El manifiesto registra versiones, tipos, métricas históricas e IDs MLflow sin rutas absolutas.

El fixture de referencia se generó una vez desde el código y modelo originales en modo lectura. Los tests comparan 7 filas deterministas y todas las columnas transformadas. La máxima diferencia de probabilidad observada fue `0.0`, con tolerancia `atol=1e-7` y `rtol=0`. La clasificación fue idéntica. La regresión confirma que la predicción con las 44 rondas difiere de la de 24 rondas, por lo que el predictor explicita `iteration_range=(0, 24)`.

## Validaciones ejecutadas

| Comando | Resultado | Tiempo o alcance |
|---|---|---|
| `uv sync --frozen --all-groups` | Correcto | 19 paquetes, entorno aislado |
| `uv run ruff format --check app tests` | Correcto | 13 archivos comprobados |
| `uv run ruff check app tests` | Correcto | Sin hallazgos |
| `uv run pytest -q` | 13 passed | 3.53 s en la validación final con TEMP bajo el workspace |
| `python -m app.fraud.train --help` | Correcto | Solo ayuda, sin entrenamiento |
| `python -m app.fraud.predict --help` | Correcto | Solo ayuda |

La validación de continuidad del 12 de diciembre confirmó que el árbol contiene los entregables previstos de Fase 1, que Git aún no se ha inicializado y que el proyecto anterior conserva el mismo SHA-256 del champion. No se creó ni modificó un repositorio Git.

El primer control de formato incluyó por error `.uv-cache` al apuntar Ruff a la raíz. Se corrigió el alcance a `app tests` y se añadió `tmp/` al ignore. uv informó que usó copia en lugar de hardlinks entre cache y entorno, lo que afecta solo el tiempo de instalación. No se modificaron archivos de dependencias ni fuente del proyecto anterior.

## Componentes y límites

Reutilizables: helper de SHA-256, layout de artifacts, configuración uv, CLI de candidate training y patrón de paridad. Específicos: seis entradas raw, transformaciones PaySim, UBJ, metadata, cutoff y split temporal.

El script de entrenamiento requiere `--allow-training`, un CSV aportado y un directorio nuevo o vacío fuera de `app/artifacts`. Solo se validaron ayuda y protecciones, sin leer dataset ni entrenar. No es una validación end-to-end.

Quedan pendientes licencia y atribución antes de publicación, confirmación docente sobre UBJ y `.pkl`, ejecución Linux, Docker/WSL, release público anterior, API, baseline, monitoreo, CI/CD, Cloud y la prueba con un segundo modelo.

La guía de revisión guiada y ejercicios se encuentra en `docs/learning/01_software_engineering.md`. La decisión de arquitectura de esta fase está en `docs/decisions/001_phase_1_foundations.md`.

## Próxima fase propuesta

Fase 2 puede añadir contrato HTTP Pydantic, factory FastAPI, `POST /predict`, manejo explícito de errores, `/health` y `/ready`, sin cambiar el predictor ni el champion. Antes de iniciar, aprobar el contrato público para tipos desconocidos, límites de request y exposición del endpoint.
