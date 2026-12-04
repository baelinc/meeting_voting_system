# Removes the backup-hotspot setup. Run by an administrator (use uninstall.bat).
$ErrorActionPreference = 'Continue'
$hosts = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
try {
  $lines = @(Get-Content $hosts | Where-Object { $_ -notmatch 'MeetingVoting-captive' })
  Set-Content -Path $hosts -Value $lines -Encoding ASCII
  ipconfig /flushdns | Out-Null
  Write-Host 'hosts file cleaned.'
} catch { Write-Host "hosts: $_" }
try { Remove-NetFirewallRule -DisplayName 'Meeting Voting System' -ErrorAction Stop; Write-Host 'Firewall rule removed.' } catch { Write-Host 'Firewall rule: nothing to remove.' }
try {
  $svc = New-Object -ComObject Schedule.Service; $svc.Connect()
  $svc.GetFolder('\').DeleteTask('MeetingVotingHotspot', 0)
  Write-Host 'Scheduled task removed.'
} catch { Write-Host 'Scheduled task: nothing to remove.' }
netsh wlan stop hostednetwork | Out-Null
$dir = Join-Path $env:ProgramData 'MeetingVoting'
if (Test-Path $dir) { Remove-Item -Recurse -Force $dir; Write-Host 'Files removed.' }
Write-Host 'Done.'
