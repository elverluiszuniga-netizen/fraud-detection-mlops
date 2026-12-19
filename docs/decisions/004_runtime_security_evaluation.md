# ADR 004: Runtime mínimo y gate de vulnerabilidades

## Estado

Aceptada temporalmente para producción: Bookworm mínimo. La imagen sólo puede
publicarse por CI mientras el inventario, el VEX y las ocho excepciones
individuales sigan siendo válidos. GHCR permanece privado hasta la revisión
administrativa posterior a la remediación.

## Contexto

El runtime original `python:3.14.5-slim-bookworm` aprobó paridad, pero Trivy
encontró 53 vulnerabilidades High/Critical. Se evaluaron imágenes Debian con
digests fijados, sin cambiar Python 3.14.5, XGBoost 3.4.1, `uv.lock`, el
champion, el contrato ni las reglas de inferencia. El gate de CI rechaza
cualquier High o Critical antes de publicar en GHCR.

## Hallazgos de Bookworm mínimo

Trivy 0.69.2, con la base de datos consultada el 13 de diciembre de 2026,
reportó los siguientes nueve hallazgos en Bookworm mínimo.

| Paquete (versión) | CVE / severidad | Relación con inferencia | Decisión técnica |
| --- | --- | --- | --- |
| `gzip` 1.12-1 | CVE-2026-41992 High | Binario del sistema, relacionado sólo con `dpkg`. | No lo usa la API; Trixie ya tiene corrección. |
| `libacl1` 2.3.1-3 | CVE-2026-54369 High | No es dependencia de Python/XGBoost/FastAPI. | Eliminable sólo en runtime mantenido sin ACL. |
| `libsystemd0` 252.39-1~deb12u2 | CVE-2026-16742 High | Dependencia de `apt`/`libapt-pkg`, no de la inferencia. | No se ejecuta `systemd-homed`; eliminable sin gestor de paquetes. |
| `libtinfo6` 6.4-4 | CVE-2025-69720 High | `ldd` lo muestra para `curses` y `readline`. | Extensiones interactivas opcionales; no retirar sin validar ABI. |
| `libudev1` 252.39-1~deb12u2 | CVE-2026-16742 High | Dependencia de `libapt-pkg`, no de la API. | Eliminable junto con la cadena de `apt`. |
| `ncurses-base` 6.4-4 | CVE-2025-69720 High | Datos terminfo no usados por la API. | Eliminable con herramientas interactivas. |
| `ncurses-bin` 6.4-4 | CVE-2025-69720 High | Contiene `infocmp`, el binario afectado. | No necesario para inferencia. |
| `perl-base` 5.36.0-7+deb12u4 | CVE-2026-9538 High | Requerido por scripts de `apt`/`dpkg`, no por Python. | No necesario en runtime. |
| `zlib1g` 1:1.2.13.dfsg-1+deb12u1 | CVE-2023-45853 Critical | `ldd` confirma `libz.so.1` para el módulo estándar `zlib`. | No retirar: Debian indica que el MiniZip afectado no se construye, pero se requiere evaluación individual. |

Los consumidores instalados de `libsystemd0`, `libudev1` y `zlib1g` fuera de
CPython fueron `apt`, `libapt-pkg` y `gpgv`. `libxgboost.so` aporta su propio
OpenMP. Fuentes: [gzip](https://security-tracker.debian.org/tracker/CVE-2026-41992),
[acl](https://security-tracker.debian.org/tracker/CVE-2026-54369),
[systemd](https://security-tracker.debian.org/tracker/CVE-2026-16742),
[ncurses](https://security-tracker.debian.org/tracker/CVE-2025-69720),
[Perl](https://security-tracker.debian.org/tracker/CVE-2026-9538) y
[zlib](https://security-tracker.debian.org/tracker/CVE-2023-45853).

## Alternativas evaluadas

| Alternativa | High / Critical | Tamaño | Resultado |
| --- | ---: | ---: | --- |
| Bookworm original | 46 / 7 | 398 MiB | Rechazada por gate. |
| Bookworm mínimo | 8 / 1 | 405.30 MiB | Seleccionada con ocho excepciones temporales y VEX verificable. |
| Trixie mínimo | 46 / 0 | 404.75 MiB | Compatible, pero demasiados High sin fix. |
| Distroless `cc-debian13` | 0 / 0 | 10.21 MiB base | Rechazada: falta `libffi.so.8`; copiarla sin inventario verificable reduce trazabilidad. |
| Distroless `python3-debian13` | 34 / 0 | 387.70 MiB | Compatible, pero añade Python 3.13 no utilizado con CVE. |

Los digests evaluados fueron `python:3.14.5-slim-bookworm@a9bee155…`,
`python:3.14.5-slim-trixie@c845af93…`,
`gcr.io/distroless/cc-debian13:nonroot@14722696…` y
`gcr.io/distroless/python3-debian13:nonroot@ea9e3457…`.

## Compatibilidad verificada del candidato Distroless Python

Builder y runtime comparten Debian 13. Cargaron Python 3.14.5, XGBoost 3.4.1,
NumPy, pandas, FastAPI, OpenSSL 3.5.10, DNS, HTTPS y extensiones nativas. Se
verificaron siete fixtures con paridad `<= 1e-7`, SHA del champion,
24 rondas, umbral 0.5, usuario `65532:65532`, healthcheck sano y apagado por
SIGTERM con código 0. El champion es root-owned y no escribible por el proceso.

En 200 solicitudes locales obtuvo p50/p95/p99 de 14.34/25.70/39.50 ms y 129 MiB
en reposo. Una carga de 4 workers x 150 solicitudes terminó sin error.

## Decisión y controles

Se selecciona `debian:bookworm-slim@sha256:8fc23199…` como runtime mínimo. El
builder conserva Python 3.14.5 y `uv.lock`; el runtime recibe sólo Python,
`/opt/venv`, la aplicación y las bibliotecas ABI necesarias (`libffi8`,
`libgomp1`, `libssl3` y certificados CA). El contenedor se ejecuta como
`appuser`; el champion queda copiado por root y no es escribible por el proceso.

`security/exceptions/bookworm-minimal.json` vincula cada High con su CVE,
paquete, versión, artefacto, responsable, controles y expiración 2027-01-12.
La decisión se revisa semanalmente: el validador rechaza un CVE o componente
nuevo, una versión distinta, una excepción vencida o una duración mayor de 30
días. No hay exclusiones por severidad ni por paquete. El `apt-get upgrade`
aplica parches disponibles de Bookworm; como los índices APT evolucionan, el
hash del inventario `f7538a…` impide publicar un cambio no revisado y exige
actualizar explícitamente la evidencia.

### Revisión 2026-12-19

El digest Bookworm se actualizó localmente a
`8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c`.
El Security Tracker de Debian marca Bookworm como corregido para
`CVE-2026-150246`; la imagen actualizada ya no recibió los hallazgos Trivy de
`login` y `passwd`. `CVE-2026-91094` sigue afectando `dpkg 1.21.23` en
Bookworm y no tiene corrección para esa release. La autorización posterior
creó una excepción individual **distinta** para la API candidata
`phase6-api-remediated`, ligada a su ID local, archivo exportado, digest de
base e inventario canónico. Expira el 2027-01-12 y se revoca ante corrección
Bookworm, cambio de componente o nueva ruta de procesamiento de paquetes. No
cubre el Job ni otros artefactos; el Job mantiene su propia excepción. No se
creó un VEX para `dpkg`.

Para CVE-2023-45853, el tracker de Debian informa que Bookworm no construye el
MiniZip vulnerable. `security/vex/bookworm-minimal.openvex.json` declara sólo
la combinación exacta `zlib1g 1:1.2.13.dfsg-1+deb12u1` como `not_affected`.
En cada build `verify_zlib_vex.py` falla si encuentra `libminizip`, cabeceras
MiniZip o el símbolo `zipOpenNewFileInZip4_64`. Esta evidencia, más el VEX, es
la base de no aplicabilidad; cualquier cambio la bloquea.

El workflow programado semanalmente genera un informe Trivy JSON y un SBOM
CycloneDX, los conserva 35 días y ejecuta el gate antes de publicar. La
publicación también genera SBOM y procedencia OCI. `Dockerfile.distroless`
permanece como evidencia de evaluación, no como runtime seleccionado.
