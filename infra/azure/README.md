# Infraestructura Azure declarativa

Este directorio no crea recursos por sí mismo. El archivo de parámetros por
defecto define una única API de Container Apps Consumption con un digest
inmutable de GHCR, escala a cero, limita la escala a una réplica y desactiva
Blob Storage. Excluye deliberadamente Log Analytics, Grafana, Prometheus,
Container Apps Jobs y MLflow: cada uno requiere una decisión aprobada de
retención, privacidad, coste y operación.

El destino de logs persistentes se fija explícitamente en `none`. Se mantienen
métricas de plataforma sin retener consola o payloads; la retención de logs para
Fase 6 requerirá un módulo y presupuesto aprobados. `apiCpu` deriva el único par
válido de memoria para Consumption: 0.25/0.5 GiB, 0.5/1 GiB, 0.75/1.5 GiB o
1/2 GiB.

`namePrefix` queda limitado a 3–6 caracteres minúsculos para que el nombre de
Storage opcional siempre permanezca dentro del límite Azure de 24 caracteres.

Validar sintaxis sin credenciales ni creación de recursos:

```powershell
az bicep build --file infra/azure/main.bicep
```

Sólo tras validar la suscripción y recibir autorización expresa de Fase 5,
previsualizar un despliegue en el grupo de recursos aprobado:

```powershell
az login --use-device-code
az account show
az deployment group what-if --resource-group '<approved-resource-group>' --template-file infra/azure/main.bicep --parameters infra/azure/main.bicepparam
```

No ejecutar `az deployment group create` sin estimación de coste revisada,
confirmación de región/cuota y autorización explícita.

## Isolated monitoring validation (not provisioned)

`monitoring_test_isolation.bicep` is a proposal for synthetic drift and
resilience tests. It uses the existing Storage account and standard ACA
environment, but would create a separate Queue, events/reports containers,
identity and Manual Job. It also updates the single Storage lifecycle policy
with the existing operational 30/180-day rules plus test-only 7/30-day rules.

Validate and preview only:

```powershell
az bicep build --file infra/azure/monitoring_test_isolation.bicep
az bicep lint --file infra/azure/monitoring_test_isolation.bicep
az deployment group what-if --resource-group '<approved-resource-group>' `
  --template-file infra/azure/monitoring_test_isolation.bicep `
  --parameters storageAccountName='<existing-storage>' `
  managedEnvironmentId='<existing-standard-aca-environment-id>' `
  jobImage='ghcr.io/<owner>/fraud-detection-mlops-monitoring@sha256:<approved>' `
  deploymentPrincipalId='<oidc-principal-id>'
```

Do not create this proposal until its inventory, role scopes, cost estimate and
the `what-if` have been reviewed and an explicit authorization is given.
