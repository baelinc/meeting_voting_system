@echo off
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
schtasks /delete /tn MeetingVotingHotspot /f
rmdir /s /q "%ProgramData%\MeetingVoting"
netsh wlan stop hostednetwork
echo Removed.
pause
