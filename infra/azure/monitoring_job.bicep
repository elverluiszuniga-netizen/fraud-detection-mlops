targetScope = 'resourceGroup'

param location string = resourceGroup().location
param namePrefix string
param managedEnvironmentId string
param jobImage string
param queueUrl string
param blobServiceUrl string
param eventsContainerName string
param reportsContainerName string
param monitoringIdentityResourceId string
@description('Client ID of the assigned Job identity; selects it explicitly for DefaultAzureCredential.')
param monitoringIdentityClientId string
param deploymentPrincipalId string
@description('Create a Manual Job for controlled validation; enable Schedule only after end-to-end gates pass.')
param scheduleEnabled bool = false
@allowed([
  'Consumption'
])
@description('Pinned standard v2 Consumption profile; dedicated and Flex profiles are prohibited.')
param workloadProfileName string = 'Consumption'

var containerAppsJobsContributorRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4e3d2b60-56ae-4dc6-a233-09c8e5a82e68')

resource job 'Microsoft.App/jobs@2025-01-01' = {
  name: '${namePrefix}-monitoring-job'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${monitoringIdentityResourceId}': {}
    }
  }
  tags: {
    workload: 'monitoring'
    managedBy: 'bicep'
    phase: '6'
  }
  properties: {
    environmentId: managedEnvironmentId
    workloadProfileName: workloadProfileName
    configuration: union({
      triggerType: scheduleEnabled ? 'Schedule' : 'Manual'
      replicaRetryLimit: 2
      replicaTimeout: 900
    }, scheduleEnabled ? {
      scheduleTriggerConfig: {
        cronExpression: '0 2 * * *'
        parallelism: 1
        replicaCompletionCount: 1
      }
    } : {
      manualTriggerConfig: {
        parallelism: 1
        replicaCompletionCount: 1
      }
    })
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
            // The valid Evidently Linux test reached 331.9 MiB RSS. Reserve
            // 1 GiB to avoid a narrow 0.5 GiB headroom while retaining a
            // short-lived Consumption execution; this is not image size.
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: [
            {
              name: 'MONITORING_QUEUE_URL'
              value: queueUrl
            }
            {
              name: 'MONITORING_BLOB_SERVICE_URL'
              value: blobServiceUrl
            }
            {
              name: 'MONITORING_EVENTS_CONTAINER'
              value: eventsContainerName
            }
            {
              name: 'MONITORING_REPORTS_CONTAINER'
              value: reportsContainerName
            }
            {
              name: 'MONITORING_MAX_MESSAGES'
              value: '1000'
            }
            {
              name: 'AZURE_CLIENT_ID'
              value: monitoringIdentityClientId
            }
          ]
        }
      ]
    }
  }
}

// CI/CD can replace only the Job image; it cannot read monitoring data or
// manage storage/RBAC. The role is scoped to this single Job.
resource ciJobsContributor 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: job
  name: guid(job.id, deploymentPrincipalId, containerAppsJobsContributorRole)
  properties: {
    principalId: deploymentPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: containerAppsJobsContributorRole
  }
}

output jobName string = job.name
