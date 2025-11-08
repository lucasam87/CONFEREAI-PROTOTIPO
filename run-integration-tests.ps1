<#
run-integration-tests.ps1

Automatiza testes de integração mínimos para o endpoint /metrics:
- Sobe (ou garante que está) o backend + db + redis via docker-compose
- Executa 3 POSTs: sem Authorization, com token correto, com token errado
- Exibe status HTTP e resposta

Uso:
PS> .\run-integration-tests.ps1

Opções via variáveis de ambiente (opcionais):
- $env:API_TOKEN -> token correto (default: confereai-token)
- $env:TEACHER_ID -> teacher id enviado no payload (default: TCH001)
- $env:COMPOSE_FILE -> caminho para docker-compose.yml (default: ./docker-compose.yml)
#>

param()

$ErrorActionPreference = 'Stop'

$composeFile = if ($env:COMPOSE_FILE) { $env:COMPOSE_FILE } else { "docker-compose.yml" }
$apiToken = if ($env:API_TOKEN) { $env:API_TOKEN } else { 'confereai-token' }
$teacherId = if ($env:TEACHER_ID) { $env:TEACHER_ID } else { 'TCH001' }

Write-Host "Using compose file: $composeFile"
Write-Host "Using API_TOKEN: $apiToken (for 'correct token' test)"
Write-Host "Using TEACHER_ID: $teacherId"

# Start required services
Write-Host "Bringing up backend, db and redis..."
docker-compose -f $composeFile up -d backend db redis | Out-Null

# Wait a bit for services to start
Start-Sleep -Seconds 4

# Payload
$payload = @{ timestamp = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'); teacher_id = $teacherId; metrics = @{ posture_score = 0.6 } }
$json = $payload | ConvertTo-Json -Depth 5

function Invoke-Post([string]$token) {
    $headers = @{}
    if ($token) { $headers['Authorization'] = "Bearer $token" }
    try {
        $resp = Invoke-WebRequest -Uri http://localhost:8000/metrics -Method POST -Body $json -ContentType 'application/json' -Headers $headers -UseBasicParsing -ErrorAction Stop
        $status = $resp.StatusCode
        $content = $resp.Content
    }
    catch {
        if ($_.Exception.Response) {
            $status = $_.Exception.Response.StatusCode.value__
            try { $content = $_.Exception.Response.GetResponseStream() | Out-String } catch { $content = $_.Exception.Message }
        }
        else {
            $status = 'error'
            $content = $_.Exception.Message
        }
    }
    return @{ status = $status; content = $content }
}

Write-Host "\nTest 1: No Authorization header"
$r1 = Invoke-Post $null
Write-Host "Status: $($r1.status)"
Write-Host "Content: $($r1.content)\n"

Write-Host "Test 2: Correct token"
$r2 = Invoke-Post $apiToken
Write-Host "Status: $($r2.status)"
Write-Host "Content: $($r2.content)\n"

Write-Host "Test 3: Wrong token"
$r3 = Invoke-Post 'wrong-token'
Write-Host "Status: $($r3.status)"
Write-Host "Content: $($r3.content)\n"

# Summary
Write-Host "Summary:"
Write-Host "  No header -> $($r1.status)"
Write-Host "  Correct token -> $($r2.status)"
Write-Host "  Wrong token -> $($r3.status)"

if (($r1.status -eq 401) -and ($r2.status -eq 200) -and ($r3.status -eq 401)) {
    Write-Host "\nIntegration tests: OK" -ForegroundColor Green
    exit 0
}
else {
    Write-Host "\nIntegration tests: FAILED" -ForegroundColor Red
    exit 2
}
