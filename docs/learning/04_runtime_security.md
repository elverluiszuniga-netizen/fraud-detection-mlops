# Runtime mínimo: builder, ABI y superficie de ataque

Una imagen de producción no necesita herramientas de construcción. En este
proyecto el builder oficial instala `uv`, resuelve el entorno exactamente con
`uv.lock` y ejecuta pruebas. El runtime sólo recibe Python, el entorno virtual,
la aplicación y el champion. Esa separación evita que `uv`, `apt`, Perl o
compiladores queden disponibles durante la inferencia.

```dockerfile
FROM ${PYTHON_IMAGE} AS builder
RUN pip install --no-cache-dir uv==0.11.16
RUN uv sync --frozen --no-dev --no-install-project

FROM ${RUNTIME_IMAGE} AS runtime
COPY --from=builder /build/.venv /opt/venv
```

Una imagen `slim` reduce paquetes, pero todavía incluye componentes generales
del sistema. Una imagen distroless reduce más la superficie: no tiene shell ni
gestor de paquetes. Esto mejora el mínimo privilegio, pero exige comprobar ABI,
bibliotecas dinámicas, señales y observabilidad. La variante `:debug` sirve
para diagnóstico, no para producción.

## ABI y bibliotecas dinámicas

La compatibilidad no se deduce del tamaño de la imagen. `ldd` confirmó que
XGBoost requiere glibc, C++, GCC y OpenMP. CPython necesita TLS, FFI y zlib;
sus extensiones opcionales interactivas usan ncurses/tinfo. Un runtime pequeño
puede fallar al importar `ctypes`, como ocurrió con `cc-debian13` sin
`libffi.so.8`.

La regla aplicada es no copiar bibliotecas entre distribuciones incompatibles.
Builder y runtime del candidato compatible fueron Debian 13. Además, cada
componente debe conservar procedencia inventariable: un resultado favorable no
vale si se obtuvo ocultando metadatos a Trivy o al SBOM.

## Vulnerabilidades sin arreglo

El gate falla ante cualquier High o Critical, incluso sin fix disponible. La
única excepción es una decisión individual de High, con paquete y versión
exactos, riesgo bajo, controles, responsable y máximo 30 días. Un VEX tampoco
es una exclusión general: en este proyecto cubre únicamente el CVE de zlib y
se acompaña de una prueba que busca MiniZip y su símbolo vulnerable dentro de
la imagen. Un CVE nuevo, una versión distinta, un inventario modificado o una
excepción vencida bloquean automáticamente la publicación.

### Ejercicio: distinguir un backport de un hallazgo nuevo

Trivy puede reportar una versión Debian como vulnerable aunque el Security
Tracker oficial marque el *source package* Bookworm como corregido por un
backport. Para `CVE-2026-150246`, `login` y `passwd` dejaron de aparecer al
usar el digest Bookworm actualizado; el tracker oficial confirmó el estado
`fixed`. Esto no justifica ocultar el hallazgo: se conserva el informe, se
contrasta paquete, versión y distribución, y sólo entonces se determina que
no corresponde una excepción ni un VEX nuevo.

En contraste, `CVE-2026-91094` afecta `dpkg 1.21.23` en Bookworm. Aunque el
servicio non-root no usa `dpkg-source`, retirar `dpkg` rompe dependencias
esenciales. Sólo tras una autorización explícita puede aceptarse temporalmente
el riesgo bajo, con una excepción individual que enumere CVE, paquete, versión,
inventario y artefacto exactos, tenga fecha de vencimiento y defina revocación.
La excepción de la API candidata no cubre el Job: cada artefacto debe tener su
propia decisión. Nunca se eliminan archivos para alterar el escáner.

## Operación segura

El proceso corre sin root, el champion se copia como root-owned y queda sólo
legible para el usuario de servicio. El healthcheck usa forma exec para no
depender de `/bin/sh`, que no existe en un runtime distroless:

```dockerfile
USER 65532:65532
HEALTHCHECK CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"]
```

La aceptación exige Ruff, Pytest, hash del champion, 24 rondas, umbral 0.5,
endpoints HTTP, paridad `<= 1e-7`, DNS, HTTPS, readiness, apagado ordenado y
pruebas de carga. El workflow semanal conserva por 35 días tanto el informe
Trivy completo como el SBOM CycloneDX, y genera procedencia/SBOM al publicar.
Ninguna optimización de tamaño sustituye estas verificaciones.

## Ejercicio resuelto: qué demuestra una ejecución vacía del Job

Una ejecución controlada del Job en Azure con cola vacía finalizó en 59 s. Sus
contadores fueron `received=0`, `persisted=0`, `duplicates=0` e `invalid=0`;
la decisión fue `insufficient_data` y Evidently no se ejecutó. También cargó
dos artefactos de baseline de forma idempotente con su managed identity.

Eso demuestra el camino de arranque, autenticación y la protección contra una
conclusión estadística sin muestra. No demuestra persistencia Queue→Blob,
idempotencia de un evento ni drift. Para el ejercicio end-to-end hay que emitir
un evento minimizado por el productor autorizado, ejecutar el Job en modo
Manual, comprobar que el Blob existe antes del ack y repetir el mismo
`event_id`; el segundo intento debe contar como duplicado sin crear otro Blob.
Nunca se debe resolver esa práctica concediendo Shared Key o acceso humano
amplio al Storage.

## Cierre de una publicación pública

Publicar no es el último paso: se consulta cada versión de GHCR, se relacionan
sus manifests y atestaciones con el digest aprobado y se vuelve a descargar la
imagen sin credenciales. Si una versión anterior contiene vulnerabilidades no
aprobadas, primero se conserva la evidencia de escaneo y se solicita una
autorización que enumere los IDs exactos a retirar. Después se confirma por API
que devuelven 404 y se repiten endpoints, paridad, hash y VEX sobre el digest
que permanece público. La receta operacional, incluida la revocación de
`delete:packages`, está en `docs/operations/phase_4_release_and_security.md`.
