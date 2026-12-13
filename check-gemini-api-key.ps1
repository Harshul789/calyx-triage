#Requires -Version 7.0

[CmdletBinding()]
param(
    [string]$EnvFile = (Join-Path $PSScriptRoot '.env')
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $EnvFile -PathType Leaf)) {
    Write-Output "Could not find the .env file at $EnvFile"
    exit 1
}

$keyLine = Get-Content -LiteralPath $EnvFile |
    Where-Object { $_ -match '^\s*(?:export\s+)?GOOGLE_API_KEY\s*=' } |
    Select-Object -Last 1

if (-not $keyLine) {
    Write-Output 'GOOGLE_API_KEY is missing from the .env file.'
    exit 1
}

$apiKey = ($keyLine -split '=', 2)[1].Trim()
$apiKey = $apiKey -replace '^"([^"]*)"\s*(?:#.*)?$', '$1'
$apiKey = $apiKey -replace "^'([^']*)'\s*(?:#.*)?$", '$1'
$apiKey = ($apiKey -replace '\s+#.*$', '').Trim()
if (-not $apiKey -or $apiKey.StartsWith('#')) {
    Write-Output 'GOOGLE_API_KEY is empty in the .env file.'
    exit 1
}

$headers = @{ 'x-goog-api-key' = $apiKey }
$baseUrl = 'https://generativelanguage.googleapis.com/v1beta'

function Get-GeminiErrorLabel($ApiResponse) {
    $errorInfo = ($ApiResponse.Content | ConvertFrom-Json -ErrorAction SilentlyContinue).error
    $reasons = @($errorInfo.details | ForEach-Object { $_.reason } | Where-Object { $_ })
    $labels = @($errorInfo.status) + $reasons | Where-Object { $_ -match '^[A-Z][A-Z_0-9]+$' }
    if ($labels) {
        return " ($($labels -join ', '))"
    }
    return ''
}

$operation = 'Model list'
try {
    $models = [System.Collections.Generic.List[object]]::new()
    $pageToken = $null
    do {
        $url = "$baseUrl/models?pageSize=100"
        if ($pageToken) {
            $url += '&pageToken=' + [uri]::EscapeDataString($pageToken)
        }

        $response = Invoke-WebRequest -Uri $url -Headers $headers -TimeoutSec 20 -SkipHttpErrorCheck
        if ($response.StatusCode -ne 200) {
            Write-Output "Model list failed: HTTP $($response.StatusCode)$(Get-GeminiErrorLabel $response)"
            exit 2
        }

        $page = $response.Content | ConvertFrom-Json
        foreach ($model in $page.models) {
            $models.Add($model)
        }
        $pageToken = $page.nextPageToken
    } while ($pageToken)

    Write-Output "Model list succeeded: HTTP 200 ($($models.Count) models)"
    foreach ($model in $models) {
        $modelId = $model.name -replace '^models/', ''
        Write-Output "  $modelId [$($model.supportedGenerationMethods -join ', ')]"
    }

    $operation = 'Text generation'
    $preferredModels = @('models/gemini-flash-latest', 'models/gemini-flash-lite-latest')
    $geminiModels = @($models | Where-Object {
        $_.name -like 'models/gemini-*' -and 'generateContent' -in $_.supportedGenerationMethods
    })
    $textModel = $geminiModels | Where-Object { $_.name -in $preferredModels } | Select-Object -First 1
    if (-not $textModel) {
        $textModel = $geminiModels | Where-Object {
            $_.name -match '^models/gemini-\d+(?:\.\d+)?-(?:flash-lite|flash|pro)(?:-preview(?:-[\d-]+)?)?$'
        } | Select-Object -First 1
    }
    if (-not $textModel) {
        Write-Output 'Text generation skipped: no standard Gemini text model was found in the list.'
        exit 3
    }

    $payload = '{"contents":[{"parts":[{"text":"Reply with exactly the word OK."}]}],"generationConfig":{"maxOutputTokens":256}}'
    $url = "$baseUrl/$($textModel.name):generateContent"
    $response = Invoke-WebRequest -Method Post -Uri $url -Headers $headers -ContentType 'application/json' -Body $payload -TimeoutSec 30 -SkipHttpErrorCheck
    $testModelId = $textModel.name -replace '^models/', ''
    if ($response.StatusCode -ne 200) {
        Write-Output "Text generation failed for ${testModelId}: HTTP $($response.StatusCode)$(Get-GeminiErrorLabel $response)"
        exit 3
    }

    $result = $response.Content | ConvertFrom-Json
    $candidate = $result.candidates | Select-Object -First 1
    $reply = ($candidate.content.parts | Where-Object { -not $_.thought } |
        ForEach-Object { $_.text }) -join ''
    if (-not $reply.Trim()) {
        Write-Output "Text generation returned HTTP 200 for $testModelId with an empty reply."
        exit 3
    }
    Write-Output "Text generation succeeded for ${testModelId}: HTTP 200"
    Write-Output "Reply: $($reply.Trim())"
} catch {
    Write-Output "$operation could not complete ($($_.Exception.GetType().Name))."
    exit 4
}
