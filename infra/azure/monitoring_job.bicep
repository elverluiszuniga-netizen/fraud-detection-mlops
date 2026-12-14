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
param deploymentPrincipalId string
@description('Create a Manual Job for controlled validation; enable Schedule only after end-to-end gates pass.')
param scheduleEnabled bool = false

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
    } : {})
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
            cpu: json('0.25')
            memory: '0.5Gi'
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
