# Informe de implementación — Fase 4

## Estado

Fase 4 cerrada el 13 de diciembre de 2026. La primera ejecución remota validó
completamente el job `Validate source and Linux image` en 1 min 47 s, pero la
publicación se detuvo antes de sus pasos porque cinco SHAs de acciones de
publicación no resolvían a etiquetas oficiales. Se verificaron las etiquetas
oficiales y se corrigieron sus pins. La ejecución posterior
[`49128564234`](https://github.com/elverluiszuniga-netizen/fraud-detection-mlops/actions/runs/49128564234)
terminó verde: validación 2 min 25 s, publicación privada/atestación 1 min 23 s.

La imagen publicada y verificada anónimamente es
`ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops@sha256:d6fe7c6cf1e50ccea600e694b80d482e2e00ef120f042252e95d8c3b6590c640`,
etiquetada `sha-af7fd58f3c14141361dc9953ba8393e710f1d9df`. El paquete es
público. Después de la auditoría se retiró únicamente la cadena previa
vulnerable: IDs `1755384002`, `1755383958` y `1755383979`; los tres devuelven
404 y no están referenciados por la cadena vigente.

## Decisiones

- Se seleccionó `debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e` como runtime Linux amd64.
- Python 3.14.5, XGBoost 3.4.1, `uv.lock`, el preprocesamiento, las 24 rondas y el umbral 0.5 no cambiaron.
- El builder oficial fijado crea `/opt/venv`; el runtime no incluye `uv` ni herramientas de prueba. Se mantienen `libgomp1`, `libffi8`, `libssl3` y certificados CA por compatibilidad ABI/TLS.
- Ocho High sin corrección disponible en Bookworm se aceptan individualmente hasta 2027-01-12, con riesgo residual bajo, controles y responsable en `security/exceptions/bookworm-minimal.json`.
- CVE-2023-45853 no es aplicable: Bookworm no construye MiniZip. El VEX es exacto para `zlib1g 1:1.2.13.dfsg-1+deb12u1` y una prueba busca rutas y símbolo MiniZip en cada build.

## Entregables modificados o creados

- `Dockerfile`: runtime Bookworm mínimo, usuario `appuser`, certificados CA y bibliotecas ABI necesarias.
- `.github/workflows/test_and_build.yml`: escaneo Trivy, SBOM CycloneDX, VEX/excepciones/inventario, artefactos retenidos 35 días y escaneo semanal.
- `.github/scripts/validate_security_exceptions.py` y `verify_zlib_vex.py`: gate fail-closed y evidencia técnica de MiniZip.
- `security/exceptions/bookworm-minimal.json` y `security/vex/bookworm-minimal.openvex.json`: decisiones vinculadas al artefacto.
- `tests/test_security_exceptions.py`: casos de excepción activa, VEX exacto, vencimiento, CVE/componente nuevo e inventario modificado.
- `docs/decisions/004_runtime_security_evaluation.md`, `docs/learning/04_runtime_security.md` y `README.md`: decisión y operación.

## Evidencia ejecutada

| Control | Resultado real |
| --- | --- |
| Ruff | 22 archivos formateados; `All checks passed`. |
| Pruebas locales | 32 passed en 2.65 s. |
| Pruebas Linux Docker | 32 passed en 3.54 s. |
| Trivy 0.69.2 | 8 High y 1 Critical; gate pasó únicamente con las ocho excepciones exactas y el VEX. |
| VEX MiniZip | Sin `libminizip`, cabeceras ni `zipOpenNewFileInZip4_64`; verificación pasó. |
| API Docker | `/health`, `/ready`, `/predict`, `/metrics`, `/docs` y `/openapi.json` respondieron; siete fixtures con tolerancia `1e-7`. |
| Champion | SHA-256 `44a20bc0e2abbd276ae94790db404248d2ab2c5d01025b00b2e4f935b6f220e4`; 24 rondas y umbral 0.5. |
| Mínimo privilegio | `user=appuser`, healthcheck `healthy`; el proceso no escribe el champion. |
| TLS y secreto | HTTPS verificó CA; no apareció `SENSITIVE-CI-SENTINEL` en logs ni en el error 422. |
| GHCR público | Pull anónimo por digest, ejecución post-eliminación, endpoints, paridad, hash, healthcheck y VEX correctos. |
| Cadena vulnerable retirada | Tag `sha-d2b08…`, índice `63ae960e…`, manifiesto `b680655c…` y atestación `6455fb7a…` eliminados con autorización; API de paquetes devuelve 404. |

## Medición local

En Docker Desktop Linux amd64, imagen recién iniciada y host sin carga
controlada: arranque hasta `/ready` 4.721 s, tamaño 405.30 MiB y memoria
176.4 MiB. La comparación de latencia extensiva corresponde a Fase 3; esta
fase repitió la paridad completa y los endpoints tras el cambio de runtime.

## Problemas y solución

- Docker Desktop no estaba disponible al inicio de la fase. La actualización de
  WSL lo resolvió y se verificaron `docker info` y `hello-world` antes de los
  builds.
- El runtime mínimo inicialmente no tenía certificados CA: HTTPS falló por
  validación de certificado. Se añadió `ca-certificates` y la prueba HTTPS pasó.
- El contenedor auxiliar de Trivy no puede leer directamente el daemon de
  Docker Desktop. Se exportó temporalmente la imagen y se ejecutó el análisis
  offline, sin instalación global ni omitir el escaneo.

## Riesgos y operación pendiente

- Las ocho excepciones expiran el 12 de enero de 2027. Un scan semanal o una
  publicación nueva las bloqueará si cambia CVE, paquete, versión o inventario.
- `apt-get upgrade` consume los parches vigentes de Bookworm; el hash de
  inventario impide publicar cualquier resultado nuevo hasta revisar y actualizar
  las decisiones. Esto es un control de reproducibilidad de la composición,
  no una garantía de identidad binaria sin un snapshot APT.
- La siguiente revisión de excepciones es antes del 12 de enero de 2027. La
  imagen se publica con digest inmutable; un nuevo commit crea otra versión y
  debe atravesar el mismo gate antes de promoción.

## Tiempo

No existe un cronómetro continuo de la Fase 4, que fue interrumpida por los
bloqueos de Docker y autenticación. Se conservan tiempos medidos de pruebas y
arranque arriba; el informe no inventa un tiempo acumulado. La última
validación pública posterior a la eliminación completó los endpoints, paridad,
hash, VEX y mínimo privilegio sin fallo.
