# Removes the backup-hotspot setup. Run by an administrator (use uninstall.bat).
$ErrorActionPreference = 'Continue'

function Retry($what, [scriptblock]$act) {
  for ($i = 1; $i -le 6; $i++) {
    try { & $act; Write-Host "OK: $what"; return $true }
    catch { Start-Sleep -Milliseconds 700 }
  }
  Write-Host "COULD NOT: $what  ($($_.Exception.Message))"
  return $false
}

# 1. Stop the task and anything it started, so nothing is holding files open
try { schtasks /end /tn MeetingVotingHotspot 2>$null | Out-Null } catch {}
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -like '*start_hotspot.ps1*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
netsh wlan stop hostednetwork 2>$null | Out-Null

# 2. Scheduled task
try {
  $svc = New-Object -ComObject Schedule.Service; $svc.Connect()
  $svc.GetFolder('\').DeleteTask('MeetingVotingHotspot', 0)
  Write-Host 'OK: scheduled task removed'
} catch { Write-Host 'OK: scheduled task (nothing to remove)' }

# 3. Firewall rule
try { Remove-NetFirewallRule -DisplayName 'Meeting Voting System' -ErrorAction Stop; Write-Host 'OK: firewall rule removed' }
catch { Write-Host 'OK: firewall rule (nothing to remove)' }

# 4. hosts file entries (retry: antivirus / DNS client can hold it briefly)
$hosts = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
Retry 'hosts file cleaned' {
  $lines = [System.IO.File]::ReadAllLines($hosts) | Where-Object { $_ -notmatch 'MeetingVoting-captive' }
  [System.IO.File]::WriteAllLines($hosts, [string[]]$lines)
} | Out-Null
ipconfig /flushdns | Out-Null

# 5. Files (retry; skip quietly if something still has them)
$dir = Join-Path $env:ProgramData 'MeetingVoting'
if (Test-Path $dir) {
  Retry 'files removed' { Remove-Item -Recurse -Force $dir -ErrorAction Stop } | Out-Null
}
Write-Host 'Finished. If anything says COULD NOT, restart the PC and run this again.'
