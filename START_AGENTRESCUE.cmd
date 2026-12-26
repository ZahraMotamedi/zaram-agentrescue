@echo off
setlocal
set "APP_DIR=%~dp0"

python.exe -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if errorlevel 1 (
  echo AgentRescue needs Python 3.12 or later on PATH.
  echo Install Python for your user, or open PowerShell in this folder and run: python --version
  pause
  exit /b 1
)

powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%APP_DIR%app.ps1"
if errorlevel 1 pause
