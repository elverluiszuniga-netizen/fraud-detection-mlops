# Operación de publicación y seguridad — Fase 4

## Artefacto operativo

Usar exclusivamente el digest publicado y no un tag mutable:

```powershell
$image = 'ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops@sha256:d6fe7c6cf1e50ccea600e694b80d482e2e00ef120f042252e95d8c3b6590c640'
docker pull $image
docker run --rm --publish 127.0.0.1:8000:8000 $image
```

Verificar `/ready`, `POST /predict`, `/metrics`, el hash del champion y la
paridad de los siete fixtures. El workflow ya automatiza estas comprobaciones
antes de publicar.

## Gate y revisión semanal

`test-and-build` se ejecuta en cada cambio, manualmente y los lunes a las
03:17 UTC. Conserva el informe Trivy JSON y el SBOM CycloneDX durante 35 días.
El gate falla ante un High/Critical nuevo, una versión de componente distinta,
un inventario modificado o una excepción vencida. Las ocho excepciones actuales
vencen el 12 de enero de 2027; no se renuevan sin nueva evaluación humana.

El VEX no silencia zlib de forma general: sólo declara no afectada la versión
Bookworm documentada y exige comprobar en el runtime la ausencia de MiniZip.

## Promoción y retirada

Cada publicación recibe un tag `sha-<commit>` y un digest. Antes de hacer
público un paquete se revisan todas sus versiones, sus manifests subordinados,
el resultado de Trivy y la atestación. Una versión no aprobada se retira sólo
con una autorización que enumere sus IDs exactos. La retirada de Fase 4 eliminó
los IDs 1755384002, 1755383958 y 1755383979; la API de GitHub confirmó 404.

## Permisos temporales

`read:packages` permite auditar versiones. `delete:packages` sólo se concede
para una retirada autorizada y debe revocarse al concluir: ejecutar
`gh auth refresh -h github.com -s read:packages` no reduce scopes existentes;
por ello, revocar `delete:packages` desde **GitHub Settings → Applications →
Authorized OAuth Apps → GitHub CLI → Revoke**, y volver a ejecutar
`gh auth login` con los scopes mínimos `repo`, `workflow`, `read:org` y
`read:packages`. Confirmar después con `gh auth status`.
