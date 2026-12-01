param([ValidateRange(1024,65535)][int]$Port=8765)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run setup before diagnosing the app.' }
try {
  $state = Invoke-RestMethod "http://127.0.0.1:$Port/api/health" -TimeoutSec 12
  $state | Select-Object mode,source,target,ollama | Format-List
} catch { throw 'AMIRA OS health endpoint is unreachable. Start the application and check the port.' }
if (-not $state.source -or -not $state.target) { throw 'Check the selected database mode, role grants and migrations.' }
if (-not $state.ollama) { Write-Host 'Ollama or its configured model is unavailable. Offline deterministic processing is available.' }
