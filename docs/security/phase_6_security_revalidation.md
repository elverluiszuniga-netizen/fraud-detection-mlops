# Fase 6 — Revalidación de seguridad y riesgo residual

Estado: gates locales superados el 14 de diciembre de 2026 (America/Lima).
No autoriza publicación, cambio de expiraciones, registro de proveedores ni
despliegue Azure.

## Artefactos evaluados

| Artefacto Linux amd64 | ID local inmutable | Inventario Debian canónico |
| --- | --- | --- |
| API `phase6-api` | `sha256:57d9390b17e823e2953b9fc6db20745b3da7cee0850d5aedd92b80c231dee4f6` | `f7538a873306a10f9a9616577899a391b3628d5388189d9e092b52d19901d7af` |
| Job `phase6-monitoring` | `sha256:a912452bb50657c16ff11df0b87b772a565b23a62b64e811d7a840fc08743e0b` | `f7538a873306a10f9a9616577899a391b3628d5388189d9e092b52d19901d7af` |

La huella canónica es `dpkg-query -W -f='${binary:Package}\t${Version}\n' |
LC_ALL=C sort | sha256sum`; entrega 92 líneas y 2,449 bytes. La misma huella
aparece en la API Fase 5 activa (`sha256:26d052…`), API Fase 6 y Job. El valor
histórico `9d9026…` no se puede reproducir: tampoco se obtiene al cambiar
orden, CRLF, UTF-8 BOM, UTF-16LE BOM o el salto final. Como no se conservó su
TSV ni comando exacto, se clasifica como una canonicalización histórica no
verificable, no como cambio de paquete, versión o imagen base.

Trivy 0.68.2 escaneó los tar exportados de ambos IDs. Cada resultado contiene
exactamente nueve hallazgos: los ocho High siguientes y `CVE-2023-45853` en
`zlib1g 1:1.2.13.dfsg-1+deb12u1` como Critical. Los SBOM CycloneDX se
generaron desde esos tar: API 145 componentes; Job 203, incluido
`evidently==0.7.23`. No apareció un High/Critical adicional por las
dependencias de monitoreo.

| CVE | Paquete y versión | Riesgo residual y control | Decisión |
| --- | --- | --- | --- |
| CVE-2026-41992 | gzip 1.12-1 | No hay ruta de descompresión expuesta; non-root y rescaneo semanal. | Bajo, excepción individual. |
| CVE-2026-54369 | libacl1 2.3.1-3 | Sin API ACL ni proceso root. | Bajo, excepción individual. |
| CVE-2026-16742 | libsystemd0 252.39-1~deb12u2 | Sin systemd-homed ni usuarios locales. | Bajo, excepción individual. |
| CVE-2025-69720 | libtinfo6 6.4-4 | Sin terminal ni CLI `infocmp` expuesta. | Bajo, excepción individual. |
| CVE-2026-16742 | libudev1 252.39-1~deb12u2 | Sin systemd-homed ni usuarios locales. | Bajo, excepción individual. |
| CVE-2025-69720 | ncurses-base 6.4-4 | Datos terminfo no ejecutables por el servicio. | Bajo, excepción individual. |
| CVE-2025-69720 | ncurses-bin 6.4-4 | `infocmp` no es invocable por API ni Job. | Bajo, excepción individual. |
| CVE-2026-9538 | perl-base 5.36.0-7+deb12u4 | Sin ejecución Perl ni entrada Archive::Tar. | Bajo, excepción individual. |

Las ocho tuplas CVE/paquete/versión se declararon por separado para API y Job
en sus propios archivos de política. Todas fueron aprobadas por el propietario,
tienen controles compensatorios y expiran el **2027-01-12**; no hay wildcard ni
extensión de plazo.

## VEX y validación de fallo cerrado

`CVE-2023-45853` no se excepciona. Los dos OpenVEX afirman `not_affected` sólo
para `zlib1g` Bookworm porque MiniZip no está instalado ni construido por ese
paquete. `verify_zlib_vex.py` se ejecutó dentro de ambas imágenes y verificó
ausencia de biblioteca/cabeceras MiniZip y de `zipOpenNewFileInZip4_64`.

`validate_security_exceptions.py` aprobó los dos reportes con la huella
canónica y la fecha de control. Sus seis pruebas cubren hallazgo nuevo,
excepción expirada, duración mayor a 30 días, riesgo no bajo, inventario
alterado y Critical sin VEX; todas pasaron. Por tanto, un cambio de componente,
un CVE nuevo o una expiración bloquea la publicación.

## Límites y siguiente control

No existe todavía una atestación remota porque estos artefactos no se han
publicado. Antes de cualquier publicación o despliegue, CI debe reconstruir,
exportar, escanear, generar SBOM, validar VEX/política y atestar el digest que
efectivamente se vaya a usar. Un nuevo resultado High/Critical, una huella
distinta o un vencimiento exige detenerse y solicitar una nueva decisión.

## Remediación local posterior: Bookworm actualizado (19 de diciembre de 2026)

El runtime se actualizó localmente al digest oficial
`debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c`.
La imagen de Job resultante fue `sha256:0c8256f856d331f4743d809b8267e56e42656d016f232598f3c8cf206098ac36`,
con 203 componentes CycloneDX, inventario Debian
`722c38271aa707a70790bbfbc95fda5d62f6cdf89b1be1e5d2a311732c6e0075`,
UID 10001 y champion `44a20bc…6f220e4` (24 rondas, umbral 0.5).

Trivy 0.68.2 redujo el resultado de 11 High a 9 High y un Critical:
desaparecieron los dos hallazgos de `login` y `passwd` para
`CVE-2026-150246`. El Debian Security Tracker clasifica Bookworm como
**fixed** para ese CVE; fue una correlación incorrecta de Trivy contra el
backport Debian. No se añadió un VEX para ello. Los ocho High preautorizados
y el VEX verificable de zlib permanecen sin cambios ni extensión.

La huella de este Job se recalculó con el formato literal de CI
`dpkg-query -W -f='${binary:Package}\t${Version}\n' | sort | sha256sum`:
92 paquetes y `722c3827…e0075`. El valor local anterior `9d9026…` fue un
artefacto no canónico causado por expansión de PowerShell y no se usa en la
política ni como evidencia de publicación.

`CVE-2026-91094` en `dpkg 1.21.23` continúa bloqueando el gate. Debian marca
Bookworm como vulnerable y pospuesto; la corrección `1.23.12` sólo está en
forky/sid. La explotación requiere una fuente 3.0 (quilt) maliciosa, enlaces
controlados y un parche que falle. El Job no ejecuta `dpkg-source`, no acepta
fuentes Debian, opera non-root y no expone shell. Una simulación APT mostró
que retirar `dpkg` rompería `dash`, `grep`, `gzip` y `perl-base`; no se hizo.
El riesgo residual es bajo y fue aceptado de forma individual para el
Monitoring Job por `elverluiszuniga-netizen`, hasta **2027-01-12**. La decisión
se revoca antes si Bookworm publica una corrección, cambia `dpkg`, aparece una
ruta de procesamiento de paquetes fuente o el rescaneo revela un hallazgo
adicional. No cubre la API ni otros artefactos.

La API Azure activa, por digest `sha256:26d052260f6c3e29cf73c5106e36e111bbd502375336a5ce5b6c7a198132e6c1`,
fue consultada sólo en lectura y escaneada localmente. Conserva los tres
hallazgos investigados: `dpkg` y los dos falsos positivos de `login/passwd`.

## Promoción controlada del Monitoring Job (19 de diciembre de 2026)

El CI reconstruyó el Job desde el commit
`8faab01360dfdf6421541aa418903ad93876b6d4`, no reutilizó la imagen local, y
publicó el índice OCI
`sha256:85ddd48ebf37c3dfcbf3950725c7ec73956a4502a10653507d6a0e3f1ccfc4b9`
(`linux/amd64`: `sha256:d3ad2b8db08c5f0dac5e6f8d1ae29af73a4f561ffe28f21ad89f6853b1d350cd`).
El run `50491682988` regeneró Trivy, SBOM CycloneDX, VEX e inventario, y
validó la política contra la huella canónica `722c3827…e0075`. La atestación
del digest se verificó independientemente con `gh attestation verify` antes del
CD OIDC `50492826961`.

El resultado del escaneo mantiene ocho High preautorizados y el High individual
`CVE-2026-91094/dpkg/1.21.23`; el Critical de zlib sigue cubierto sólo por el
VEX MiniZip verificable. La excepción de dpkg no cubre la API, no es un falso
positivo y expira el **2027-01-12**. Sus condiciones de revocación son:
corrección de Bookworm, cambio de versión/inventario, nueva ruta que procese
paquetes fuente Debian o nuevo hallazgo High/Critical. Los CVE de `login` y
`passwd` no reaparecieron en el runtime actualizado y no tienen excepción.
