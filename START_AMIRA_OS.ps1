param([ValidateSet('demo','real','file')][string]$Mode='demo',[ValidateRange(1024,65535)][int]$Port=8765)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Run .\SETUP_AMIRA_OS.ps1 first.' }
if (-not (Test-Path 'frontend\dist\index.html')) { throw 'Compiled frontend missing. Run setup with -RebuildFrontend.' }
$env:AMIRA_MODE = $Mode
if ($Mode -eq 'real' -and (-not $env:AMIRA_SOURCE_DSN -or -not $env:AMIRA_TARGET_DSN)) { throw 'Set approved source and target DSNs. See README.md.' }
& $python -c 'import os; from backend.app import get_data; from backend.storage import initialize, read; initialize(); read(); get_data() if os.environ["AMIRA_MODE"] != "file" else None'
if ($LASTEXITCODE -ne 0) { throw 'Startup health check failed. Check credentials, roles, grants, and target migration.' }
Write-Host "Open http://127.0.0.1:$Port in your browser. Use Ctrl+C to stop."
& $python -m uvicorn backend.app:app --host 127.0.0.1 --port $Port --workers 1 --no-access-log
if ($LASTEXITCODE -ne 0) { throw 'AMIRA OS could not start. Check whether the port is already in use.' }
