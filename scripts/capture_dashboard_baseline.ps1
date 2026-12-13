#Requires -Version 7.0

[CmdletBinding()]
param(
    [string]$Branch = 'Pune',
    [string]$ReportDate = '2026-12-10',
    [string]$SandboxUrl = 'http://127.0.0.1:8100',
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$day = [datetime]::ParseExact($ReportDate, 'yyyy-MM-dd', [cultureinfo]::InvariantCulture)
$apiDate = $day.ToString('yyyy-MM-dd', [cultureinfo]::InvariantCulture)
$branchParam = [uri]::EscapeDataString($Branch)
$sandboxOrigin = $SandboxUrl.TrimEnd('/')
$dailyUrl = "$sandboxOrigin/api/daily?end_date=$apiDate&days=1&branch=$branchParam"
$ledgerUrl = "$sandboxOrigin/api/ledger?date=$apiDate&branch=$branchParam"

$daily = Invoke-RestMethod -Uri $dailyUrl -TimeoutSec 10
$ledger = Invoke-RestMethod -Uri $ledgerUrl -TimeoutSec 10
$dailyRow = $daily | Where-Object date -eq $apiDate
if ($null -eq $dailyRow.net_collection -or $null -eq $ledger.net_total) {
    throw 'The sandbox did not return both totals for the requested branch and date.'
}

$dashboardTotal = [decimal]$dailyRow.net_collection
$ledgerTotal = [decimal]$ledger.net_total
$snapshot = [pscustomobject][ordered]@{
    captured_at_ist = [datetimeoffset]::UtcNow.ToOffset([timespan]::FromMinutes(330)).ToString('o')
    branch = $Branch
    report_date = $apiDate
    currency = 'INR'
    dashboard_net_collection = $dashboardTotal
    ledger_net_total = $ledgerTotal
    ledger_minus_dashboard = $ledgerTotal - $dashboardTotal
    ledger_row_count = $ledger.total_rows
    dashboard_url = $dailyUrl
    ledger_url = $ledgerUrl
}

$json = $snapshot | ConvertTo-Json
if ($OutputPath) {
    $json | Out-File -LiteralPath $OutputPath -Encoding utf8 -NoClobber
}
$json
