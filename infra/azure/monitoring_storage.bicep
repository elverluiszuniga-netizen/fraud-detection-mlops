targetScope = 'resourceGroup'

param location string = resourceGroup().location
param namePrefix string
param apiPrincipalId string
param jobPrincipalId string

var storageName = toLower('${namePrefix}mon${uniqueString(resourceGroup().id)}')
var storageDnsSuffix = environment().suffixes.storage
var queueSenderRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'c6a89b2d-59bc-44d0-9896-0f6e12d7b80a')
var queueProcessorRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '8a0f0c08-91a1-4084-bc3d-661d67233fed')
var blobContributorRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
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
    publicNetworkAccess: 'Enabled'
  }
}

// Soft delete is configured on the blob service, not at account level. It is a
// seven-day recovery window deliberately shorter than the event lifecycle.
resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
  properties: {
    deleteRetentionPolicy: {
      enabled: true
      days: 7
    }
  }
}

resource eventsQueue 'Microsoft.Storage/storageAccounts/queueServices/queues@2023-05-01' = {
  name: '${storage.name}/default/monitoring-events'
  properties: {
    metadata: {
      purpose: 'minimized-monitoring-events'
    }
  }
}

resource eventsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  name: '${storage.name}/default/monitoring-events'
  properties: {
    publicAccess: 'None'
  }
}

resource reportsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  name: '${storage.name}/default/monitoring-reports'
  properties: {
    publicAccess: 'None'
  }
}

resource lifecycle 'Microsoft.Storage/storageAccounts/managementPolicies@2023-05-01' = {
  parent: storage
  name: 'default'
  properties: {
    policy: {
      rules: [
        {
          name: 'delete-expired-events'
          enabled: true
          type: 'Lifecycle'
          definition: {
            filters: {
              blobTypes: [
                'blockBlob'
              ]
              prefixMatch: [
                'monitoring-events/events/'
              ]
            }
            actions: {
              baseBlob: {
                delete: {
                  daysAfterModificationGreaterThan: 30
                }
              }
            }
          }
        }
        {
          name: 'delete-expired-reports'
          enabled: true
          type: 'Lifecycle'
          definition: {
            filters: {
              blobTypes: [
                'blockBlob'
              ]
              prefixMatch: [
                'monitoring-reports/'
              ]
            }
            actions: {
              baseBlob: {
                delete: {
                  daysAfterModificationGreaterThan: 180
                }
              }
            }
          }
        }
      ]
    }
  }
}

resource apiQueueSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: eventsQueue
  name: guid(eventsQueue.id, apiPrincipalId, queueSenderRole)
  properties: {
    principalId: apiPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: queueSenderRole
  }
}

resource jobQueueProcessor 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: eventsQueue
  name: guid(eventsQueue.id, jobPrincipalId, queueProcessorRole)
  properties: {
    principalId: jobPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: queueProcessorRole
  }
}

resource jobEventsBlobWriter 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: eventsContainer
  name: guid(eventsContainer.id, jobPrincipalId, blobContributorRole)
  properties: {
    principalId: jobPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: blobContributorRole
  }
}

resource jobReportsBlobWriter 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: reportsContainer
  name: guid(reportsContainer.id, jobPrincipalId, blobContributorRole)
  properties: {
    principalId: jobPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: blobContributorRole
  }
}

output queueUrl string = 'https://${storage.name}.queue.${storageDnsSuffix}/monitoring-events'
output blobServiceUrl string = 'https://${storage.name}.blob.${storageDnsSuffix}'
// SDK clients receive container names, not ARM's three-segment resource name.
output eventsContainerName string = 'monitoring-events'
output reportsContainerName string = 'monitoring-reports'
