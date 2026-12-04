# Runs as SYSTEM via the "MeetingVotingHotspot" scheduled task.
# Starts the hosted-network hotspot and turns on connection sharing so phones get an address.
$ssid = 'MeetingVoting'; $key = 'meeting2024'
$log  = "$env:ProgramData\MeetingVoting\hotspot.log"
function Log($m) { "$(Get-Date -Format s)  $m" | Out-File -Append -Encoding utf8 $log }
# Captive portal: point phones' "is there internet?" probes at this PC so the backup page pops up.
# (Windows connection sharing resolves DNS using this PC's hosts file.)
try {
  $hosts = "$env:SystemRoot\System32\drivers\etc\hosts"
  $names = 'connectivitycheck.gstatic.com','connectivitycheck.android.com','clients3.google.com','captive.apple.com','detectportal.firefox.com'
  $keep = @(Get-Content $hosts | Where-Object { $_ -notmatch 'MeetingVoting-captive' })
  $add  = $names | ForEach-Object { "192.168.137.1 $_ # MeetingVoting-captive" }
  Set-Content -Path $hosts -Value ($keep + $add) -Encoding ASCII
  ipconfig /flushdns | Out-Null
} catch { Log "hosts update failed: $_" }

try {
  netsh wlan set hostednetwork mode=allow ssid=$ssid key=$key | Out-Null
  if ((netsh wlan show hostednetwork) -notmatch 'Status\s*:\s*Started') {
    $o = netsh wlan start hostednetwork 2>&1 | Out-String
    Log "start: $($o.Trim())"
    Start-Sleep -Seconds 4
  } else { Log 'already started' }

  $m = New-Object -ComObject HNetCfg.HNetShare
  $hosted = $null; $cands = @()
  foreach ($c in $m.EnumEveryConnection) {
    $p = $m.NetConnectionProps.Invoke($c)
    if ($p.DeviceName -like '*Hosted Network*') { $hosted = $c }
    elseif ($p.Status -eq 2 -and $p.DeviceName -notlike '*Loopback*' -and $p.DeviceName -notlike '*Virtual*') { $cands += ,@($c, $p) }
  }
  if (-not $hosted)        { Log 'ERROR: hosted network adapter not found'; exit 1 }
  if ($cands.Count -eq 0)  { Log 'ERROR: no connected network to share from (connect to WiFi/Ethernet)'; exit 1 }
  foreach ($c in $m.EnumEveryConnection) {
    $cfg = $m.INetSharingConfigurationForINetConnection.Invoke($c)
    if ($cfg.SharingEnabled) { $cfg.DisableSharing() }
  }
  $pick = $cands | Where-Object { $_[1].Name -match 'Wi-?Fi|Wireless' } | Select-Object -First 1
  if (-not $pick) { $pick = $cands[0] }
  $m.INetSharingConfigurationForINetConnection.Invoke($pick[0]).EnableSharing(0)
  $m.INetSharingConfigurationForINetConnection.Invoke($hosted).EnableSharing(1)
  Log "OK shared from $($pick[1].Name)"
} catch { Log "ERROR: $_"; exit 1 }
