targetScope = 'subscription'

@description('Azure region selected after availability, price, and latency review.')
param location string = 'southcentralus'

@description('Dedicated resource group name for this project only.')
@minLength(3)
@maxLength(90)
param resourceGroupName string

@description('Short lowercase project prefix used for resources inside the group.')
@minLength(3)
@maxLength(6)
param namePrefix string = 'fdmlop'

@description('Immutable, security-approved GHCR digest to deploy.')
param containerImage string

@secure()
@minLength(32)
@description('Bearer token passed only to the ACA secret configuration.')
param metricsBearerToken string

@description('Monthly cost budget in USD. Alerts are notifications, not a spending cap.')
@minValue(1)
@maxValue(5)
param monthlyBudgetUsd int = 5

@description('First day of a month, in UTC, used to begin the monthly budget.')
param budgetStartDate string

@description('GitHub Environment name trusted by the federated credential.')
param githubEnvironment string = 'azure-production'

@description('Exact GitHub OIDC subject, including immutable GitHub owner and repository IDs when configured.')
param githubOidcSubject string

@description('Container App CPU profile. Memory is paired in the resource-group module.')
@allowed([
  '0.25'
  '0.5'
  '0.75'
  '1.0'
])
param apiCpu string = '0.5'

@minValue(0)
@maxValue(1)
param minReplicas int = 0

@minValue(1)
@maxValue(1)
param maxReplicas int = 1

@minValue(1)
@maxValue(1)
param concurrentRequests int = 1

@description('Creates only the approved durable-capture and monitoring resources.')
param enableMonitoring bool = false

@description('Immutable image digest for the isolated monitoring Job.')
param monitoringJobImage string = ''

var oidcIdentityName = '${namePrefix}-github-oidc'
resource projectResourceGroup 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
  tags: {
    project: 'fraud-detection-mlops'
    managedBy: 'bicep'
    phase: '5'
    costCenter: 'student'
    deleteAfter: '2027-01-31'
  }
}

module githubDeploymentIdentity 'identity.bicep' = {
  name: 'github-oidc-${uniqueString(projectResourceGroup.id)}'
  scope: projectResourceGroup
  params: {
    identityName: oidcIdentityName
    githubOidcSubject: githubOidcSubject
    githubEnvironment: githubEnvironment
  }
}

resource monthlyBudget 'Microsoft.Consumption/budgets@2023-05-01' = {
  name: '${namePrefix}-monthly-cost'
  properties: {
    amount: monthlyBudgetUsd
    category: 'Cost'
    timeGrain: 'Monthly'
    timePeriod: {
      startDate: budgetStartDate
      endDate: '2027-11-22T00:00:00Z'
    }
    notifications: {
      actual80: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 80
        contactEmails: []
        contactGroups: []
        contactRoles: [
          'Owner'
        ]
      }
      forecast100: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 100
        thresholdType: 'Forecasted'
        contactEmails: []
        contactGroups: []
        contactRoles: [
          'Owner'
        ]
      }
    }
  }
}

module inferenceService 'main.bicep' = {
  name: 'fraud-inference-${uniqueString(projectResourceGroup.id)}'
  scope: projectResourceGroup
  params: {
    location: location
    namePrefix: namePrefix
    containerImage: containerImage
    metricsBearerToken: metricsBearerToken
    deploymentPrincipalId: githubDeploymentIdentity.outputs.managedIdentityPrincipalId
    apiCpu: apiCpu
    minReplicas: minReplicas
    maxReplicas: maxReplicas
    concurrentRequests: concurrentRequests
    enableBlobStorage: false
    enableMonitoring: enableMonitoring
    monitoringQueueUrl: enableMonitoring ? monitoringStorage!.outputs.queueUrl : ''
    deploymentId: containerImage
    monitoringProducerIdentityResourceId: enableMonitoring ? monitoringProducerIdentity!.outputs.resourceId : ''
    monitoringProducerIdentityClientId: enableMonitoring ? monitoringProducerIdentity!.outputs.clientId : ''
  }
}

module monitoringProducerIdentity 'monitoring_identity.bicep' = if (enableMonitoring) {
  name: 'monitoring-producer-identity-${uniqueString(projectResourceGroup.id)}'
  scope: projectResourceGroup
  params: {
    identityName: '${namePrefix}-monitoring-producer'
  }
}

module monitoringJobIdentity 'monitoring_identity.bicep' = if (enableMonitoring) {
  name: 'monitoring-job-identity-${uniqueString(projectResourceGroup.id)}'
  scope: projectResourceGroup
  params: {
    identityName: '${namePrefix}-monitoring-job'
  }
}

module monitoringStorage 'monitoring_storage.bicep' = if (enableMonitoring) {
  name: 'monitoring-storage-${uniqueString(projectResourceGroup.id)}'
  scope: projectResourceGroup
  params: {
    location: location
    namePrefix: namePrefix
    apiPrincipalId: monitoringProducerIdentity!.outputs.principalId
    jobPrincipalId: monitoringJobIdentity!.outputs.principalId
  }
}

module monitoringJob 'monitoring_job.bicep' = if (enableMonitoring) {
  name: 'monitoring-job-${uniqueString(projectResourceGroup.id)}'
  scope: projectResourceGroup
  params: {
    location: location
    namePrefix: namePrefix
    managedEnvironmentId: monitoringEnvironment!.outputs.managedEnvironmentId
    jobImage: monitoringJobImage
    queueUrl: monitoringStorage!.outputs.queueUrl
    blobServiceUrl: monitoringStorage!.outputs.blobServiceUrl
    eventsContainerName: monitoringStorage!.outputs.eventsContainerName
    reportsContainerName: monitoringStorage!.outputs.reportsContainerName
    monitoringIdentityResourceId: monitoringJobIdentity!.outputs.resourceId
    monitoringIdentityClientId: monitoringJobIdentity!.outputs.clientId
    deploymentPrincipalId: githubDeploymentIdentity.outputs.managedIdentityPrincipalId
  }
}

module monitoringEnvironment 'monitoring_environment.bicep' = if (enableMonitoring) {
  name: 'monitoring-environment-${uniqueString(projectResourceGroup.id)}'
  scope: projectResourceGroup
  params: {
    environmentName: '${namePrefix}-aca-monitoring-env'
    location: location
  }
}

output resourceGroup string = projectResourceGroup.name
output managedIdentityClientId string = githubDeploymentIdentity.outputs.managedIdentityClientId
output managedIdentityPrincipalId string = githubDeploymentIdentity.outputs.managedIdentityPrincipalId
output githubFederatedCredentialName string = githubDeploymentIdentity.outputs.githubFederatedCredentialName
output apiFqdn string = inferenceService.outputs.apiFqdn
output deployedImage string = containerImage
output monitoringStorageName string = enableMonitoring ? split(monitoringStorage!.outputs.blobServiceUrl, '.')[0] : ''
output monitoringJobName string = enableMonitoring ? monitoringJob!.outputs.jobName : ''
