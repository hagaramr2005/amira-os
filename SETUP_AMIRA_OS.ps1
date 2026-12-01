param([switch]$RebuildFrontend)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw 'Install Python 3.12 with the Windows Python Launcher (py).' }
py -3.12 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 is unavailable or virtual environment creation failed.' }
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (Test-Path 'wheels') {
  & $python -m pip install --no-index --find-links wheels -r requirements.txt
} else {
  & $python -m pip install -r requirements.txt
}
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Use 64-bit Python 3.12, or install requirements.txt from PyPI.' }
if ($RebuildFrontend) {
  if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Install Node.js 22.12+ to rebuild the frontend.' }
  Push-Location frontend
  try {
    npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
    npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
  } finally { Pop-Location }
}
if (-not (Test-Path 'frontend\dist\index.html')) { throw 'Compiled frontend missing. Run setup with -RebuildFrontend.' }
& $python -c 'import fastapi, uvicorn, sqlalchemy, alembic, psycopg'
if ($LASTEXITCODE -ne 0) { throw 'Backend import failed.' }
Write-Host 'AMIRA OS setup complete. Run .\START_AMIRA_OS.ps1'
