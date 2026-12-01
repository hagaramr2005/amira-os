@echo off
setlocal
cd /d "%~dp0"
set AMIRA_MODE=clean
set AMIRA_CLEAN_DB=runtime\amira-clean.sqlite3
set AMIRA_DEMO_DB=runtime\clean-app-state.sqlite3
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m uvicorn backend.app:app --host 127.0.0.1 --port 8765
) else (
  py -3.12 -m uvicorn backend.app:app --host 127.0.0.1 --port 8765
)
