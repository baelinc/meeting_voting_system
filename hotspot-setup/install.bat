@echo off
REM One-time setup for the backup hotspot. Must be run by an administrator.
REM After this, regular users never need admin rights to use the hotspot.
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo Requesting administrator rights...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
echo.
echo Done. Press any key to close.
pause >nul
