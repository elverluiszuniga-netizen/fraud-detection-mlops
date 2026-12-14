# Operación de Fase 5 — Azure

## Consultas seguras

```powershell
az containerapp show --resource-group rg-fdmlop-prod-brs --name fdmlop-fraud-api
az containerapp revision list --resource-group rg-fdmlop-prod-brs --name fdmlop-fraud-api
az costmanagement query --type Usage --scope /subscriptions/<subscription-id>
```

No imprimir secretos de Container Apps ni usar `az containerapp secret show` en
consolas, tickets o documentación.

## Rotación del token de métricas

1. Generar 32 bytes mediante un CSPRNG en la memoria del operador.
2. Pasarlo a Bicep por `METRICS_BEARER_TOKEN`; nunca como parámetro de línea de
   comandos, archivo versionado o salida.
3. Aplicar el template y enviar el mismo valor por stdin a
   `gh secret set METRICS_BEARER_TOKEN --env azure-production`.
4. Eliminar la variable de la sesión, comprobar sólo el nombre con
   `gh secret list`, y validar 401, 403 y 200 desde un entorno autorizado.

La revocación consiste en otra rotación. Si se sospecha filtración, rotar antes
de investigar logs y marcar la evidencia que pueda contener el secreto como
restringida.

## Entrega y rollback

El CD no se ejecuta manualmente: se dispara tras CI exitoso en `main` y exige
OIDC, digest y atestación. Para un rollback de emergencia, elegir un digest
seguro previamente atestado y validarlo con `/ready` y las fixtures antes de
mantenerlo como destino. No usar imágenes previas a la protección de `/metrics`.

```powershell
az containerapp update --resource-group rg-fdmlop-prod-brs `
  --name fdmlop-fraud-api --image 'ghcr.io/<owner>/fraud-detection-mlops@sha256:<approved>' `
  --revision-suffix rollback
```

Registrar el motivo, digest previo/nuevo, resultado de paridad y hora. Volver a
Bicep/CI para que el estado declarativo no quede divergente.

## Diagnóstico

- `401 /metrics`: falta `Authorization: Bearer`; no significa que la API falló.
- `403 /metrics`: token inválido o rotado.
- `503 /metrics`: el token no fue configurado; rotar y desplegar antes de
  habilitar scrape.
- `413 /predict`: reducir cuerpo; el límite por defecto es 65,536 bytes.
- Cold start: esperar hasta ~33 segundos según la medición de Fase 5 antes de
  declararlo incidente. No crear un sondeo frecuente porque evita escala a cero.
