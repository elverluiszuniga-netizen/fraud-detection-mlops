# Informe de implementación — Fase 3

**Fecha:** 12 de diciembre de 2026
**Alcance:** imagen OCI local Linux amd64. Sin Git, CI/CD, publicación ni cloud.

## Decisiones y archivos

- `Dockerfile`: base `python:3.14.5-slim-bookworm` fijada al digest `sha256:a9bee15510a364124aa24692899d269835683b883de42f7ebec8c293cf679ccb`, build multietapa y una etapa `test` que ejecuta Pytest en Linux.
- `.dockerignore`: excluye entornos, caches, temporales, secretos, datos, notebooks y metadatos de desarrollo.
- Runtime Debian Bookworm instala solo `libgomp1` de sistema para OpenMP y ejecuta como `appuser` UID 10001.
- `README.md`, `docs/decisions/003_container_runtime.md` y la matriz de requisitos documentan los comandos y evidencia.

## Incidente de infraestructura y resolución

Al inicio, Docker CLI estaba instalado pero el pipe `dockerDesktopLinuxEngine` no existía porque Docker Desktop no tenía operativo el backend WSL. El propietario actualizó WSL con permisos administrativos. Después de ello se verificaron `docker info` y `docker run --rm --platform linux/amd64 hello-world`; el engine reportó Docker Desktop Linux amd64 29.5.2. El acceso automatizado requirió permiso local para el socket de Docker Desktop, sin modificar Docker Desktop, WSL ni recursos remotos.

## Comandos y resultados ejecutados

| Control ejecutado | Resultado |
|---|---|
| `docker build --platform linux/amd64 --target test --tag fraud-detection-mlops:test .` | Build correcto y **26 pruebas aprobadas en 1.84 s** dentro de Linux amd64 |
| `docker build --platform linux/amd64 --target runtime --tag fraud-detection-mlops:0.1.0-local .` | Imagen runtime correcta |
| `docker run` temporal con publicación en `127.0.0.1:8001` | `/health`, `/ready`, `/docs`, `/openapi.json` y `/predict`: 200 |
| `/metrics` | Contador de predicciones y `process_resident_memory_bytes` presentes |
| Healthcheck Docker | `healthy` |
| `docker exec ... id` | Usuario `appuser`, UID `10001` |
| `docker exec ... sha256sum` | Champion `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4` |

## Paridad e integridad

Se enviaron por HTTP real las siete filas de `tests/fixtures/original_reference.json`. La diferencia absoluta máxima fue `0.0`, inferior a la tolerancia explícita `1e-7`, y las siete clases coincidieron. La API mantuvo `24` rondas efectivas y umbral `0.5`. No se reentrenó ni modificó el UBJ.

## Compatibilidad y mediciones

`uv sync --frozen` dentro del build instaló Python 3.14.5, XGBoost 3.4.1 y todas las ruedas Linux amd64 registradas en `uv.lock`. La carga del predictor y las pruebas verificaron XGBoost más `libgomp1` en el contenedor. La imagen final ocupa **417,549,619 bytes (398.21 MiB)**.

En Docker Desktop Linux amd64 local, con la imagen recién construida y solicitudes HTTP secuenciales desde el host, el tiempo hasta `/ready` fue **3.182 s**. Sobre los siete fixtures, la latencia host-a-contenedor fue **15.826 ms** en promedio y **39.136 ms** máxima. No representan un benchmark de producción.

Una solicitud inválida que contenía un identificador centinela recibió 422 sin reflejarlo en la respuesta, y el mismo centinela no apareció en logs del contenedor. Los logs continuaron siendo JSON operativo, sin payloads.

## Riesgos y preparación posterior

No quedan bloqueos para la siguiente fase autorizada. La imagen incluye `nvidia-nccl-cu13` por la resolución Linux actual de XGBoost, lo que aumenta el tamaño. Toda optimización futura debe mantener lock, hash y paridad. Faltan CI/CD, registry, despliegue, autenticación, límites y monitoreo externo, expresamente fuera de esta fase.

**Tiempo activo de implementación y validación:** aproximadamente 35 minutos, sin incluir la espera por la actualización administrativa de WSL.
