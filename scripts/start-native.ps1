param([int]$FrontendPort = 5173, [int]$BackendPort = 8000)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root
$python = Join-Path $Root '.venv/Scripts/python.exe'
if (!(Test-Path $python)) { throw 'Create .venv and install backend/requirements.txt before starting.' }
$runtime = Join-Path $Root '.local'
New-Item -ItemType Directory -Path $runtime -Force | Out-Null
$pidFile = Join-Path $runtime 'native-pids.json'
if (Test-Path $pidFile) { throw 'Run scripts/stop-native.ps1 before starting another instance.' }
$secretFile = Join-Path $runtime 'native-secret'
if (!(Test-Path $secretFile)) {
    [IO.File]::WriteAllText($secretFile, [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)))
}
$env:JWT_SECRET = Get-Content -Raw $secretFile
$env:VITE_PROXY_TARGET = "http://127.0.0.1:$BackendPort"
Push-Location 'backend'
try {
    & $python -m alembic upgrade head
    if ($LASTEXITCODE) { throw 'Database migration failed.' }
    & $python -m app.seed --history
    if ($LASTEXITCODE) { throw 'Demo seed failed.' }
} finally { Pop-Location }
$apiArgs = @{
    FilePath = $python
    WorkingDirectory = (Join-Path $Root 'backend')
    ArgumentList = '-m','uvicorn','app.main:app','--host','127.0.0.1','--port',"$BackendPort",'--no-access-log'
    RedirectStandardOutput = (Join-Path $runtime 'api.log')
    RedirectStandardError = (Join-Path $runtime 'api-errors.log')
}
$webArgs = @{
    FilePath = (Get-Command node).Source
    WorkingDirectory = (Join-Path $Root 'frontend')
    ArgumentList = 'node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',"$FrontendPort",'--strictPort'
    RedirectStandardOutput = (Join-Path $runtime 'web.log')
    RedirectStandardError = (Join-Path $runtime 'web-errors.log')
}
$api = Start-Process -WindowStyle Hidden -PassThru @apiArgs
try { $vite = Start-Process -WindowStyle Hidden -PassThru @webArgs }
catch { Stop-Process -InputObject $api; throw }
@($api, $vite) | ForEach-Object { @{ id = $_.Id; ticks = $_.StartTime.ToUniversalTime().Ticks } } |
    ConvertTo-Json | Set-Content -LiteralPath $pidFile -Encoding utf8
$urls = "http://127.0.0.1:$BackendPort/health/ready", "http://127.0.0.1:$FrontendPort/"
foreach ($url in $urls) {
    $ready = $false
    for ($i = 0; $i -lt 40 -and !$ready; $i++) {
        try { $ready = (Invoke-WebRequest $url -TimeoutSec 1).StatusCode -eq 200 }
        catch { Start-Sleep -Milliseconds 300 }
    }
    if (!$ready) { throw "Startup check failed for $url. Inspect .local logs and run stop-native.ps1." }
}
Write-Output "Storefront http://127.0.0.1:$FrontendPort/"
Write-Output "OpenAPI    http://127.0.0.1:$BackendPort/docs"
