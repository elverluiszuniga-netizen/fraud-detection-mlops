targetScope = 'resourceGroup'

@description('Short lowercase project prefix used in names of monitoring resources.')
param namePrefix string = 'fdmlop'

// This foundation deliberately excludes the API and Job images. It permits
// durable storage/RBAC to be created and validated before either workload is
// published or updated.
module producerIdentity 'monitoring_identity.bicep' = {
  name: 'monitoring-producer-identity'
  params: {
    identityName: '${namePrefix}-monitoring-producer'
  }
}

module jobIdentity 'monitoring_identity.bicep' = {
  name: 'monitoring-job-identity'
  params: {
    identityName: '${namePrefix}-monitoring-job'
  }
}

module storage 'monitoring_storage.bicep' = {
  name: 'monitoring-storage'
  params: {
    namePrefix: namePrefix
    apiPrincipalId: producerIdentity.outputs.principalId
    jobPrincipalId: jobIdentity.outputs.principalId
  }
}

output queueUrl string = storage.outputs.queueUrl
output blobServiceUrl string = storage.outputs.blobServiceUrl
output eventsContainerName string = storage.outputs.eventsContainerName
output reportsContainerName string = storage.outputs.reportsContainerName
output producerIdentityResourceId string = producerIdentity.outputs.resourceId
output producerIdentityClientId string = producerIdentity.outputs.clientId
output producerPrincipalId string = producerIdentity.outputs.principalId
output jobIdentityResourceId string = jobIdentity.outputs.resourceId
output jobPrincipalId string = jobIdentity.outputs.principalId
output jobIdentityClientId string = jobIdentity.outputs.clientId
