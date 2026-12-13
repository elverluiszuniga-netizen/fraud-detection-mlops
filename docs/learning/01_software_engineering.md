# Fase 1: ingeniería de software y paridad

## Propósito

Esta fase convierte un modelo ya elegido en un componente reproducible y comprobable. Empaquetar un modelo consiste en reunir el binario inmutable, su manifiesto, las transformaciones y las dependencias necesarias para obtener el mismo resultado. Todavía no existe API ni despliegue.

## Mapa del repositorio

```mermaid
flowchart LR
  Raw[Seis columnas raw] --> Features[app/fraud/features.py]
  Features --> Matrix[Matriz float32 ordenada]
  Matrix --> Predictor[app/fraud/predictor.py]
  Artifact[UBJ y manifest] --> Predictor
  Predictor --> Result[score y prediction]
  Fixtures[tests/fixtures] --> Tests[Pruebas de paridad]
```

`app/fraud` contiene decisiones del caso de fraude. `app/core` contiene utilidades reutilizables, como el hash de un artifact. `app/artifacts` contiene el UBJ y su manifiesto. `tests` protege el contrato. `docs/decisions` registra por qué se eligió cada solución. `train.py` crea candidatos en una carpeta externa y nunca sustituye al champion.

## Flujo principal

1. `engineer_features` recibe `step`, `amount`, `oldbalanceOrg`, `oldbalanceDest`, `nameDest` y `type`.
2. Valida finitud y no negatividad en las cuatro bases numéricas.
3. Construye ratio, indicadores, merchant y dummies. Un tipo desconocido activa `type_UNKNOWN`. Un `nameDest` nulo produce merchant igual a cero, tal como el código original.
4. `to_model_matrix` exige el orden exacto y convierte a `float32`. Rechaza desbordamiento.
5. `FraudPredictor` valida manifiesto y hash antes de cargar el UBJ. Su llamada usa las 24 rondas efectivas.

```python
matrix = to_model_matrix(engineer_features(frame))
scores = model.predict_proba(matrix, iteration_range=(0, 24))[:, 1]
prediction = (scores >= 0.5).astype("uint8")
```

Los type hints muestran las entradas y salidas esperadas, por ejemplo `Path` y `NDArray[np.float32]`. Los docstrings aclaran invariantes y motivos técnicos. Las funciones mantienen una responsabilidad. Un error de feature o artifact se detiene temprano con un mensaje claro.

## Por qué 24 rondas

El archivo UBJ guarda 44 árboles. El entrenamiento histórico detuvo el modelo temprano en `best_iteration=23`, por lo que su camino validado abarca `[0, 24)`. Cargar el UBJ y pedir todas las rondas modifica las probabilidades. La prueba de regresión calcula ambas rutas y exige que difieran, para detectar una futura simplificación incorrecta.

## Dependencias reproducibles

`pyproject.toml` declara intención y grupos. `uv.lock` fija la resolución exacta y hashes. `requirements.txt` es una exportación compatible con evaluadores que esperan ese formato. El entorno local se instala con:

```powershell
$env:UV_CACHE_DIR = "$PWD/.uv-cache"
uv sync --frozen --all-groups
uv run ruff format --check app tests
uv run ruff check app tests
uv run pytest -q
```

`--frozen` rechaza una resolución que no coincida con el lock. El archivo de requirements representa solo el runtime, sin pytest ni Ruff. Los wheels se resolvieron para Windows amd64 y Linux amd64. Falta ejecutar el contenedor Linux.

## Ejecución local y diagnóstico

Consultar la ayuda, sin entrenar:

```powershell
uv run python -m app.fraud.predict --help
uv run python -m app.fraud.train --help
```

El futuro scoring admite un JSON de objetos raw. El entrenamiento exige `--allow-training`, un CSV indicado y un directorio nuevo o vacío fuera de `app/artifacts`. Para diagnosticar `Champion SHA-256 mismatch`, comparar el hash de `app/artifacts/XGBoost.ubj` con el manifiesto. Para `Unexpected model feature names or order`, revisar el resultado de `engineer_features`. Para desbordamiento, revisar escalas de entradas antes del cast. No se deben sustituir valores faltantes por cero.

## Paridad

`tests/fixtures/original_reference.json` fue generado con el transformador y modelo del proyecto anterior en solo lectura. Las pruebas comparan nombres, orden, valores derivados, dtype, score con `atol=1e-7` y clase exacta. Cubren tipos conocidos, desconocido, nulo, ceros, merchant, frontera de 0.01, extremos, NaN, negativos, cast float32, campos faltantes y threshold adyacente.

## Ejercicios

1. Cambia temporalmente un nombre en `FEATURE_NAMES` y ejecuta la suite. Solución: el test de orden y el predictor deben fallar, mostrando que el orden es contrato.
2. Ejecuta `uv run python -m app.fraud.train --dataset demo.csv --output-dir app/artifacts`. Solución: la validación rechaza la ruta antes de leer o entrenar el dataset.
3. Sustituye de forma temporal `(0, 24)` por una predicción sin rango. Solución: `test_effective_rounds_are_explicit_and_differ_from_full_artifact` detecta la diferencia. Revierte el experimento antes de guardar cambios.

Un modelo de Credit Scoring reutilizaría hashes, lock, CLI, pruebas de artifact y la interfaz de predictor. Reemplazaría el contrato raw, transformaciones, artifact, decisión y baseline del dominio.

## Fase 2: exposición HTTP sin alterar el scoring

`app/main.py` adapta el predictor validado a FastAPI y `app/fraud/schemas.py` conserva el contrato específico de fraude. La carga se realiza una vez al iniciar el proceso y `/health` responde por el proceso, mientras `/ready` exige champion disponible. Una solicitud inválida recibe 422, la falta de modelo 503 y un fallo interno una respuesta segura 500.

Ejecutar `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` y consultar `/docs` permite revisar el contrato. `/metrics` contiene datos agregados de operación, no transacciones. El diagrama, ejemplo y comandos reproducibles están en `README.md`; el razonamiento arquitectónico queda registrado en `docs/decisions/002_api_contract_and_instrumentation.md`.

## Fase 3: mismo contrato en Linux

`Dockerfile` ejecuta primero la suite en Linux amd64 y después crea un runtime menor, con el entorno runtime y `app/`. El hash y el modelo no cambian: el contenedor vuelve a ejecutar sus validaciones al iniciar. `libgomp1` aporta OpenMP a XGBoost y `appuser` evita ejecutar la API como root. Consultar `/ready`, en vez de solo comprobar que el proceso vive, convierte el healthcheck en una prueba de disponibilidad real del champion.

Para repetir la evidencia se usa `docker build --target test` y después `docker run` con un puerto local. El README contiene los comandos de inicio y parada. La imagen es una base para fases posteriores, no una sustitución de CI, registro, autenticación ni despliegue.
