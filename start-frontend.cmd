@echo off
setlocal
set "PROJECT_ROOT=%~dp0"
set "FRONTEND_PORT=%~1"
set "BACKEND_PORT=%~2"
if not defined FRONTEND_PORT set "FRONTEND_PORT=16539"
if not defined BACKEND_PORT set "BACKEND_PORT=12653"
echo FRONTEND_LAUNCHER_START port=%FRONTEND_PORT% backend_port=%BACKEND_PORT%

where pwsh.exe >nul 2>nul
if errorlevel 1 (
  echo PowerShell 7 ^(pwsh.exe^) is required.
  exit /b 2
)

pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%scripts\start-frontend-local.ps1" -FrontendPort "%FRONTEND_PORT%" -BackendPort "%BACKEND_PORT%"
exit /b %ERRORLEVEL%
