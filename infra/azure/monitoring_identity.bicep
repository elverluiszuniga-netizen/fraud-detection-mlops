targetScope = 'resourceGroup'

param identityName string

resource monitoringIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: resourceGroup().location
  tags: {
    project: 'fraud-detection-mlops'
    purpose: 'monitoring-job-data-plane'
    managedBy: 'bicep'
  }
}

output principalId string = monitoringIdentity.properties.principalId
output resourceId string = monitoringIdentity.id
output clientId string = monitoringIdentity.properties.clientId
