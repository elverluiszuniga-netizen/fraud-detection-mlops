using './main.bicep'

param metricsBearerToken = readEnvironmentVariable('METRICS_BEARER_TOKEN')
param deploymentPrincipalId = readEnvironmentVariable('DEPLOYMENT_PRINCIPAL_ID')

param namePrefix = 'fdmlop'
param containerImage = 'ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops@sha256:1f81e4c31e591bec2017e2b921e55d76b5e8aedc861620381cc1317ab521e6bd'
param apiCpu = '0.5'
param minReplicas = 0
param maxReplicas = 1
param concurrentRequests = 1
param enableBlobStorage = false
