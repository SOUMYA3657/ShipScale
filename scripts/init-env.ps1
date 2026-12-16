$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (Test-Path '.env') {
    Write-Output '.env already exists'
    exit 0
}
$content = Get-Content -Raw '.env.example'
foreach ($name in 'POSTGRES_PASSWORD', 'RABBITMQ_PASSWORD', 'JWT_SECRET', 'GRAFANA_ADMIN_PASSWORD') {
    $secret = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $content = $content -replace "(?m)^$name=\r?$", "$name=$secret"
}
Set-Content -LiteralPath '.env' -Value $content -Encoding utf8
Write-Output 'Created local .env with generated secrets.'
