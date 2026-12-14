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
