[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$EnvironmentResourceId
)

$apiVersion = '2026-07-01'
$environment = az rest --method get --url "${EnvironmentResourceId}?api-version=$apiVersion" --output json |
    ConvertFrom-Json

if ($environment.properties.environmentMode -ne 'WorkloadProfiles') {
    throw "Monitoring Jobs require WorkloadProfiles; received '$($environment.properties.environmentMode)'."
}

$consumption = @($environment.properties.workloadProfiles) |
    Where-Object { $_.name -eq 'Consumption' -and $_.workloadProfileType -eq 'Consumption' }
if ($consumption.Count -ne 1) {
    throw 'The monitoring environment must contain exactly one Consumption workload profile.'
}

[pscustomobject]@{
    Name = $environment.name
    EnvironmentMode = $environment.properties.environmentMode
    ConsumptionProfile = $consumption[0].name
    ProvisioningState = $environment.properties.provisioningState
} | ConvertTo-Json -Compress
