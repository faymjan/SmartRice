@echo off
setlocal
set "PROJECT_ROOT=%~dp0"

where pwsh.exe >nul 2>nul
if errorlevel 1 (
  echo PowerShell 7 ^(pwsh.exe^) is required.
  exit /b 2
)

pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%scripts\stop-frontend-local.ps1"
exit /b %ERRORLEVEL%
