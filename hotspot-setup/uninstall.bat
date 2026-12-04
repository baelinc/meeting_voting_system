@echo off
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell -NoProfile -Command "$h=\"$env:SystemRoot\System32\drivers\etc\hosts\"; (Get-Content $h) | Where-Object { $_ -notmatch 'MeetingVoting-captive' } | Set-Content $h -Encoding ASCII; Remove-NetFirewallRule -DisplayName 'Meeting Voting System' -ErrorAction SilentlyContinue"
schtasks /delete /tn MeetingVotingHotspot /f
rmdir /s /q "%ProgramData%\MeetingVoting"
netsh wlan stop hostednetwork
echo Removed.
pause
