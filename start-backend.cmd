@echo off
setlocal
set "PROJECT_ROOT=%~dp0"
set "BACKEND_PORT=%~1"
if not defined BACKEND_PORT set "BACKEND_PORT=12653"
echo BACKEND_LAUNCHER_START port=%BACKEND_PORT%

where pwsh.exe >nul 2>nul
if errorlevel 1 (
  echo PowerShell 7 ^(pwsh.exe^) is required.
  exit /b 2
)

pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%scripts\start-backend-local-secure.ps1" -BackendPort "%BACKEND_PORT%"
exit /b %ERRORLEVEL%
