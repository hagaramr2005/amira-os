@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 (
    echo Install Python 3.12 x64 with the Windows Python Launcher, then try again.
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, sqlalchemy" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install --no-index --find-links wheels -r requirements.txt
  if errorlevel 1 (
    echo Setup did not finish. Confirm 64-bit Python 3.12 and extract all ZIP contents.
    pause
    exit /b 1
  )
)
if /i "%~1"=="real" (
  echo Open http://127.0.0.1:8765 after the server starts.
  ".venv\Scripts\python.exe" -m backend.launch_real
  if errorlevel 1 pause
  exit /b
)
if /i "%~1"=="demo" (
  set "AMIRA_MODE=demo"
  set "AMIRA_DEMO_DB=runtime/demo_app.sqlite3"
  set "AMIRA_POS_DB=runtime/demo_pos.sqlite3"
  powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8770 -State Listen -ErrorAction SilentlyContinue) { exit 1 }"
  if errorlevel 1 (
    echo Port 8770 is already in use. AMIRA OS may already be running at http://127.0.0.1:8770
    pause
    exit /b 1
  )
  echo Synthetic demo with POS, no Ollama needed. Open http://127.0.0.1:8770 after the server starts.
  ".venv\Scripts\python.exe" -m uvicorn backend.app:app --host 127.0.0.1 --port 8770 --workers 1 --no-access-log
  if errorlevel 1 pause
  exit /b
)
set "AMIRA_MODE=file"
set "AMIRA_DEMO_DB=runtime/file_app.sqlite3"
echo Open http://127.0.0.1:8767/#imports after the server starts.
".venv\Scripts\python.exe" -m uvicorn backend.app:app --host 127.0.0.1 --port 8767 --workers 1 --no-access-log
if errorlevel 1 (
  echo AMIRA OS could not start. Check whether port 8767 is already in use.
  pause
)
