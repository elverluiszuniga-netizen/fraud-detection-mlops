targetScope = 'resourceGroup'

@description('Name of the standard v2 environment dedicated to batch monitoring.')
param environmentName string = 'fdmlop-aca-monitoring-env'

@description('The standard environment must remain in the approved Azure region.')
param location string = resourceGroup().location

// This property is intentionally explicit. Omitting it allowed the original
// inference environment to be provisioned as Express, where ACA Jobs are not
// supported. Only the serverless Consumption profile is configured: no
// Dedicated/Flex profile, VNet, private endpoint, or Log Analytics workspace.
resource monitoringEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' = {
  name: environmentName
  location: location
  tags: {
    workload: 'fraud-monitoring-batch'
    managedBy: 'bicep'
    phase: '6'
    environmentRole: 'standard-v2-consumption'
  }
  properties: {
    environmentMode: 'WorkloadProfiles'
    workloadProfiles: [
      {
        name: 'Consumption'
        workloadProfileType: 'Consumption'
      }
    ]
  }
}

output managedEnvironmentId string = monitoringEnvironment.id
output managedEnvironmentName string = monitoringEnvironment.name
output expectedEnvironmentMode string = 'WorkloadProfiles'
output workloadProfileName string = 'Consumption'
