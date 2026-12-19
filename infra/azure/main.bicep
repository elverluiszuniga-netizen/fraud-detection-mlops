targetScope = 'resourceGroup'

@description('Azure region. Validate availability for the student subscription before deployment.')
param location string = resourceGroup().location

@description('Prefix used only for Azure resource names.')
@minLength(3)
@maxLength(6)
param namePrefix string

@description('Immutable public GHCR digest approved by CI/CD, never a mutable tag.')
param containerImage string

@secure()
@minLength(32)
@description('Bearer token stored as an ACA secret and used only to protect /metrics.')
param metricsBearerToken string

@description('Principal ID of the GitHub Actions user-assigned managed identity.')
param deploymentPrincipalId string

@description('CPU cores allocated to one inference replica. Memory is derived as a valid Consumption pair.')
@allowed([
  '0.25'
  '0.5'
  '0.75'
  '1.0'
])
param apiCpu string = '0.5'

@description('Zero keeps the inference API at scale-to-zero outside requests.')
@minValue(0)
@maxValue(1)
param minReplicas int = 0

@description('Hard cost and blast-radius cap for inference replicas.')
@minValue(1)
@maxValue(3)
param maxReplicas int = 1

@description('Initial per-replica HTTP concurrency. Raise only after load testing.')
@minValue(1)
@maxValue(20)
param concurrentRequests int = 1

@description('Enables Azure Blob Storage only when approved for persisted evidence or drift windows.')
param enableBlobStorage bool = false

@description('Enables durable monitoring capture after its storage resources are provisioned.')
param enableMonitoring bool = false

@description('Queue URL injected into the API only when monitoring is enabled.')
param monitoringQueueUrl string = ''

@description('Immutable deployment identifier recorded in monitoring events.')
param deploymentId string = 'unknown'

@description('User-assigned identity with queue-sender permissions for the API producer.')
param monitoringProducerIdentityResourceId string = ''

@description('Client ID for the API queue-sender identity. Required by DefaultAzureCredential when capture is enabled.')
param monitoringProducerIdentityClientId string = ''

var environmentName = '${namePrefix}-aca-env'
var appName = '${namePrefix}-fraud-api'
var storageName = toLower('${namePrefix}mlops${uniqueString(resourceGroup().id)}')
var apiMemory = apiCpu == '0.25' ? '0.5Gi' : apiCpu == '0.5' ? '1Gi' : apiCpu == '0.75' ? '1.5Gi' : '2Gi'
var containerAppsContributorRoleDefinitionId = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '358470bc-b998-42bd-ab17-a7e34c199c0f'
)

resource environment 'Microsoft.App/managedEnvironments@2025-01-01' = {
  name: environmentName
  location: location
  tags: {
    workload: 'fraud-inference'
    managedBy: 'bicep'
    phase: '5'
  }
  // This is the pre-existing Express inference environment. Its historical
  // mode is recorded in the Phase 6 ADR; it is never used for batch Jobs.
  properties: {}
}

resource api 'Microsoft.App/containerApps@2025-01-01' = {
  name: appName
  location: location
  identity: enableMonitoring ? {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${monitoringProducerIdentityResourceId}': {}
    }
  } : null
  tags: {
    workload: 'fraud-inference'
    managedBy: 'bicep'
    model: 'champion-immutable'
  }
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      activeRevisionsMode: 'Single'
      secrets: [
        {
          name: 'metrics-bearer-token'
          value: metricsBearerToken
        }
      ]
      ingress: {
        external: true
        targetPort: 8000
        transport: 'auto'
        allowInsecure: false
        traffic: [
          {
            latestRevision: true
            weight: 100
          }
        ]
      }
    }
    template: {
      containers: [
        {
          name: 'fraud-api'
          image: containerImage
          resources: {
            cpu: json(apiCpu)
            memory: apiMemory
          }
          env: concat([
            {
              name: 'OMP_NUM_THREADS'
              value: '1'
            }
            {
              name: 'OPENBLAS_NUM_THREADS'
              value: '1'
            }
            {
              name: 'METRICS_BEARER_TOKEN'
              secretRef: 'metrics-bearer-token'
            }
            {
              name: 'MAX_REQUEST_BODY_BYTES'
              value: '65536'
            }
            {
              name: 'RELEASE_ID'
              value: deploymentId
            }
          ], enableMonitoring ? [
            {
              name: 'MONITORING_QUEUE_URL'
              value: monitoringQueueUrl
            }
            {
              name: 'AZURE_CLIENT_ID'
              value: monitoringProducerIdentityClientId
            }
            {
              name: 'DEPLOYMENT_ID'
              value: deploymentId
            }
            {
              name: 'MONITORING_CAPTURE_TIMEOUT_SECONDS'
              value: '1'
            }
            {
              name: 'MONITORING_CAPTURE_ATTEMPTS'
              value: '2'
            }
          ] : [])
          probes: [
            {
              type: 'Startup'
              httpGet: {
                path: '/ready'
                port: 8000
              }
              initialDelaySeconds: 1
              periodSeconds: 10
              timeoutSeconds: 3
              failureThreshold: 12
            }
            {
              type: 'Liveness'
              httpGet: {
                path: '/health'
                port: 8000
              }
              initialDelaySeconds: 30
              periodSeconds: 30
              timeoutSeconds: 3
              failureThreshold: 3
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/ready'
                port: 8000
              }
              initialDelaySeconds: 30
              periodSeconds: 10
              timeoutSeconds: 3
              failureThreshold: 3
            }
          ]
        }
      ]
      scale: {
        minReplicas: minReplicas
        maxReplicas: maxReplicas
        rules: [
          {
            name: 'http-concurrency'
            http: {
              metadata: {
                concurrentRequests: string(concurrentRequests)
              }
            }
          }
        ]
      }
    }
  }
}

resource ciContainerAppsContributor 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: api
  name: guid(api.id, deploymentPrincipalId, containerAppsContributorRoleDefinitionId)
  properties: {
    principalId: deploymentPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: containerAppsContributorRoleDefinitionId
  }
}

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = if (enableBlobStorage) {
  name: storageName
  location: location
  kind: 'StorageV2'
  sku: {
    name: 'Standard_LRS'
  }
  properties: {
    accessTier: 'Hot'
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
  }
}

output apiName string = api.name
output apiFqdn string = api.properties.configuration.ingress.fqdn
output ciRoleAssignmentId string = ciContainerAppsContributor.id
output managedEnvironmentId string = environment.id
output blobStorageEnabled bool = enableBlobStorage
output blobStorageName string = enableBlobStorage ? storage.name : ''
