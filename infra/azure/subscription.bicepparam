using './subscription.bicep'

param location = 'brazilsouth'
param resourceGroupName = 'rg-fdmlop-prod-brs'
param namePrefix = 'fdmlop'
param containerImage = 'ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops@sha256:d6fe7c6cf1e50ccea600e694b80d482e2e00ef120f042252e95d8c3b6590c640'
param monthlyBudgetUsd = 5
param budgetStartDate = '2026-12-01T00:00:00Z'
param githubRepository = 'elverluiszuniga-netizen/fraud-detection-mlops'
param githubEnvironment = 'azure-production'
param apiCpu = '0.5'
param minReplicas = 0
param maxReplicas = 1
param concurrentRequests = 1
