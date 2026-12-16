$ErrorActionPreference = 'Stop'
$file = Join-Path $PSScriptRoot '../.local/native-pids.json'
if (!(Test-Path -LiteralPath $file)) { return }
foreach ($item in (Get-Content -Raw -LiteralPath $file | ConvertFrom-Json)) {
    $process = Get-Process -Id $item.id -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().Ticks -eq $item.ticks) {
        taskkill.exe /PID $process.Id /T /F | Out-Null
    }
}
Remove-Item -LiteralPath $file
