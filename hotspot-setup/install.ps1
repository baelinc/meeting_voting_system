# One-time setup. Run by an administrator (use install.bat).
$ErrorActionPreference = 'Stop'
$dir = "$env:ProgramData\MeetingVoting"
New-Item -Force -ItemType Directory $dir | Out-Null
Copy-Item "$PSScriptRoot\start_hotspot.ps1" "$dir\start_hotspot.ps1" -Force
# Only admins/SYSTEM may change the script (it runs as SYSTEM); everyone may read it.
icacls $dir /inheritance:r /grant:r "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" "Users:(OI)(CI)RX" | Out-Null

# Let phones on the hotspot reach the app (port 5000) and the captive-portal redirect (port 80).
Remove-NetFirewallRule -DisplayName 'Meeting Voting System' -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName 'Meeting Voting System' -Direction Inbound -Protocol TCP -LocalPort 80,5000 -Action Allow -Profile Any | Out-Null

$xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers><BootTrigger><Enabled>true</Enabled></BootTrigger></Triggers>
  <Principals><Principal id="A"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="A"><Exec>
    <Command>powershell.exe</Command>
    <Arguments>-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "$dir\start_hotspot.ps1"</Arguments>
  </Exec></Actions>
</Task>
"@
# SDDL: SYSTEM + Administrators full control; all logged-in users may read and RUN the task.
$sddl = 'D:(A;;FA;;;SY)(A;;FA;;;BA)(A;;FRFX;;;AU)'
$svc = New-Object -ComObject Schedule.Service; $svc.Connect()
$svc.GetFolder('\').RegisterTask('MeetingVotingHotspot', $xml, 6, 'SYSTEM', $null, 5, $sddl) | Out-Null
Write-Host 'Installed. Starting the hotspot now...'
schtasks /run /tn MeetingVotingHotspot | Out-Null
Start-Sleep -Seconds 8
Get-Content "$dir\hotspot.log" -Tail 5 -ErrorAction SilentlyContinue
