# ADR 003: runtime OCI Linux amd64

## Contexto

La API validada debe ejecutarse en Linux sin alterar el champion ni sus dependencias fijadas. XGBoost necesita la biblioteca OpenMP del sistema y las pruebas deben ejecutarse dentro de la misma familia de plataforma que el runtime.

## Decisión

- Usar `python:3.14.5-slim-bookworm` Linux amd64 fijada al digest de imagen verificado localmente.
- Usar un build multietapa. `builder` resuelve `uv.lock`; `test` instala el grupo de desarrollo y ejecuta Pytest; `runtime` copia solo el entorno runtime y `app/`.
- Instalar `libgomp1` en runtime para OpenMP/XGBoost y ejecutar como `appuser` UID/GID 10001.
- Mantener un healthcheck contra `/ready`, ya que valida disponibilidad del champion además del proceso.
- Excluir caches, entornos, secretos, datos, notebooks y archivos temporales del contexto de build mediante `.dockerignore`.

## Consecuencias

La imagen final no contiene `uv`, Pytest, Ruff ni los tests. Las dependencias de aplicación permanecen fijadas por `uv.lock`; `uv==0.11.16` es una herramienta de build versionada fuera del runtime. La dependencia Linux `nvidia-nccl-cu13`, transitiva de XGBoost 3.4.1 en el lock actual, eleva el tamaño final y se conserva para no divergir de la resolución validada.
