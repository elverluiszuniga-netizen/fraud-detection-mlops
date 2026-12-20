targetScope = 'resourceGroup'

param storageAccountName string
param managedEnvironmentId string
param jobImage string
param deploymentPrincipalId string

var queueProcessorRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '8a0f0c08-91a1-4084-bc3d-661d67233fed')
var queueDataContributorRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '974c5e8b-45b9-4653-ba55-5f855dd0fb88')
var blobContributorRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
var jobsContributorRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4e3d2b60-56ae-4dc6-a233-09c8e5a82e68')

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: storageAccountName
}

resource testIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'fdmlop-monitoring-test'
  location: resourceGroup().location
  tags: {
    purpose: 'synthetic-monitoring-validation-only'
    managedBy: 'bicep'
  }
}

resource testQueue 'Microsoft.Storage/storageAccounts/queueServices/queues@2023-05-01' = {
  name: '${storage.name}/default/monitoring-test-events'
  properties: {
    metadata: {
      purpose: 'synthetic-isolated-monitoring-tests'
    }
  }
}

resource testEvents 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  name: '${storage.name}/default/monitoring-test-events'
  properties: {
    publicAccess: 'None'
  }
}

resource testReports 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  name: '${storage.name}/default/monitoring-test-reports'
  properties: {
    publicAccess: 'None'
  }
}

// This policy intentionally includes the two existing production rules. Storage
// management policy is a singleton, so omitting them would replace its complete
// rule set. Only the two test prefixes below are new.
resource lifecyclePolicy 'Microsoft.Storage/storageAccounts/managementPolicies@2023-05-01' = {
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
        {
          name: 'delete-expired-monitoring-test-events'
          enabled: true
          type: 'Lifecycle'
          definition: {
            filters: {
              blobTypes: [
                'blockBlob'
              ]
              prefixMatch: [
                'monitoring-test-events/events/'
              ]
            }
            actions: {
              baseBlob: {
                delete: {
                  daysAfterModificationGreaterThan: 7
                }
              }
            }
          }
        }
        {
          name: 'delete-expired-monitoring-test-reports'
          enabled: true
          type: 'Lifecycle'
          definition: {
            filters: {
              blobTypes: [
                'blockBlob'
              ]
              prefixMatch: [
                'monitoring-test-reports/'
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
      ]
    }
  }
}

resource testJob 'Microsoft.App/jobs@2025-01-01' = {
  name: 'fdmlop-monitoring-test-job'
  location: resourceGroup().location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${testIdentity.id}': {}
    }
  }
  properties: {
    environmentId: managedEnvironmentId
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Manual'
      replicaRetryLimit: 2
      replicaTimeout: 900
      manualTriggerConfig: {
        parallelism: 1
        replicaCompletionCount: 1
      }
    }
    template: {
      containers: [
        {
          name: 'monitoring-job'
          image: jobImage
          command: [
            'python'
            '-m'
            'monitoring.job'
          ]
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: [
            {
              name: 'MONITORING_QUEUE_URL'
              value: 'https://${storage.name}.queue.${environment().suffixes.storage}/monitoring-test-events'
            }
            {
              name: 'MONITORING_BLOB_SERVICE_URL'
              value: 'https://${storage.name}.blob.${environment().suffixes.storage}'
            }
            {
              name: 'MONITORING_EVENTS_CONTAINER'
              value: 'monitoring-test-events'
            }
            {
              name: 'MONITORING_REPORTS_CONTAINER'
              value: 'monitoring-test-reports'
            }
            {
              name: 'MONITORING_MAX_MESSAGES'
              value: '1000'
            }
            {
              name: 'AZURE_CLIENT_ID'
              value: testIdentity.properties.clientId
            }
          ]
        }
      ]
    }
  }
}

resource testQueueRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: testQueue
  name: guid(testQueue.id, testIdentity.name, queueProcessorRole)
  properties: {
    principalId: testIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: queueProcessorRole
  }
}

// The OIDC principal may inject explicitly synthetic messages only into the
// isolated queue. Azure has no narrower built-in Queue Sender role; this scope
// prevents any operational-queue or Blob data-plane access.
resource testQueueCiRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: testQueue
  name: guid(testQueue.id, deploymentPrincipalId, queueDataContributorRole)
  properties: {
    principalId: deploymentPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: queueDataContributorRole
  }
}

resource testEventsRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: testEvents
  name: guid(testEvents.id, testIdentity.name, blobContributorRole)
  properties: {
    principalId: testIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: blobContributorRole
  }
}

resource testReportsRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: testReports
  name: guid(testReports.id, testIdentity.name, blobContributorRole)
  properties: {
    principalId: testIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: blobContributorRole
  }
}

resource testJobCiRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: testJob
  name: guid(testJob.id, deploymentPrincipalId, jobsContributorRole)
  properties: {
    principalId: deploymentPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: jobsContributorRole
  }
}
