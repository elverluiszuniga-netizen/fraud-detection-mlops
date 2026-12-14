using './subscription.bicep'

param location = 'brazilsouth'
param resourceGroupName = 'rg-fdmlop-prod-brs'
param namePrefix = 'fdmlop'
param containerImage = 'ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops@sha256:1f81e4c31e591bec2017e2b921e55d76b5e8aedc861620381cc1317ab521e6bd'
param metricsBearerToken = readEnvironmentVariable('METRICS_BEARER_TOKEN')
param monthlyBudgetUsd = 5
param budgetStartDate = '2026-12-01T00:00:00Z'
param githubEnvironment = 'azure-production'
param githubOidcSubject = 'repo:elverluiszuniga-netizen@343310120/fraud-detection-mlops@1494534709:environment:azure-production'
param apiCpu = '0.5'
param minReplicas = 0
param maxReplicas = 1
param concurrentRequests = 1
param enableMonitoring = true
// Replaced only with a CI-attested immutable digest before deployment.
param monitoringJobImage = 'ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops@sha256:1f81e4c31e591bec2017e2b921e55d76b5e8aedc861620381cc1317ab521e6bd'
