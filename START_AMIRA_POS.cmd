@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if not exist ".venv\Scripts\python.exe" goto failed
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, sqlalchemy" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install --no-index --find-links wheels -r requirements.txt
  if errorlevel 1 goto failed
)
set "AMIRA_MODE=pos"
set "AMIRA_DEMO_DB=runtime/pos-shell.sqlite3"
echo Open http://127.0.0.1:8768/#pos
".venv\Scripts\python.exe" -m uvicorn backend.app:app --host 127.0.0.1 --port 8768 --workers 1 --no-access-log
if not errorlevel 1 exit /b 0
:failed
echo Check Python 3.12 x64, the bundled wheels, and whether port 8768 is free.
pause
exit /b 1
