targetScope = 'resourceGroup'

@description('User-assigned managed identity used only by GitHub Actions OIDC.')
param identityName string

@description('Exact GitHub OIDC subject emitted for the approved repository and environment.')
@minLength(1)
param githubOidcSubject string

@description('Name suffix used only to identify this federated credential.')
param githubEnvironment string

resource deploymentIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: resourceGroup().location
  tags: {
    project: 'fraud-detection-mlops'
    purpose: 'github-actions-oidc'
    managedBy: 'bicep'
  }
}

resource githubFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: deploymentIdentity
  name: 'github-${githubEnvironment}'
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: 'https://token.actions.githubusercontent.com'
    subject: githubOidcSubject
  }
}

output managedIdentityClientId string = deploymentIdentity.properties.clientId
output managedIdentityPrincipalId string = deploymentIdentity.properties.principalId
output githubFederatedCredentialName string = githubFederatedCredential.name
