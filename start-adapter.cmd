@echo off
setlocal
set "PROJECT_ROOT=%~dp0"
set "ADAPTER_PORT=%~1"
if not defined ADAPTER_PORT set "ADAPTER_PORT=18088"

where pwsh.exe >nul 2>nul
if errorlevel 1 (
  echo PowerShell 7 ^(pwsh.exe^) is required.
  exit /b 2
)

pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%scripts\ensure-adapter-local.ps1" -Port "%ADAPTER_PORT%" -AttachLog
exit /b %ERRORLEVEL%
