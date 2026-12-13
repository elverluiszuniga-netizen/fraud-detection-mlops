using './main.bicep'

param namePrefix = 'fdmlop'
param containerImage = 'ghcr.io/elverluiszuniga-netizen/fraud-detection-mlops@sha256:d6fe7c6cf1e50ccea600e694b80d482e2e00ef120f042252e95d8c3b6590c640'
param apiCpu = '0.5'
param minReplicas = 0
param maxReplicas = 1
param concurrentRequests = 1
param enableBlobStorage = false
