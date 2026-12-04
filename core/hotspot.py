"""
Meeting Voting System
Designed by Johnathan Evans

core/hotspot.py
───────────────
Optional backup WiFi hotspot hosted by the Display PC.

If ESP32 hardware fails, a phone or laptop joins this hotspot and opens
    http://192.168.137.1:5000/backup
which asks which seat / role they are (see display/backup.html).

Start order (first that works wins):
  1. Windows Mobile Hotspot (WinRT tethering API, via PowerShell) — Win10 1607+
  2. netsh hostednetwork (older drivers; needs Administrator)

Every attempt is recorded in `self.log` so the UI can show *why* it failed.
"""

import ctypes
import subprocess
import threading

SSID     = "MeetingVoting"
PASSWORD = "meeting2024"
TASK_NAME = "MeetingVotingHotspot"
HOTSPOT_IP = "192.168.137.1"          # Windows ICS default
BACKUP_URL = f"http://{HOTSPOT_IP}:5000/backup"

_PS_HEADER = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime]
[void][Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]
$asOp = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$asAct = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and !$_.IsGenericMethod })[0]
function AwaitOp($op, $type) { $t = $asOp.MakeGenericMethod($type).Invoke($null, @($op)); [void]$t.Wait(-1); $t.Result }
function AwaitAct($a) { $t = $asAct.Invoke($null, @($a)); [void]$t.Wait(-1) }
$prof = [Windows.Networking.Connectivity.NetworkInformation]::GetInternetConnectionProfile()
if (-not $prof) { $prof = [Windows.Networking.Connectivity.NetworkInformation]::GetConnectionProfiles() | Select-Object -First 1 }
if (-not $prof) { Write-Output 'RESULT|NOPROFILE|No network connection profile. Connect the PC to WiFi or Ethernet once, then retry.'; exit 0 }
$mgr = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager]::CreateFromConnectionProfile($prof)
"""

_PS_START = _PS_HEADER + r"""
if ($mgr.TetheringOperationalState -eq 1) { AwaitOp ($mgr.StopTetheringAsync()) ([Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult]) | Out-Null }
$cfg = $mgr.GetCurrentAccessPointConfiguration()
$cfg.Ssid = '__SSID__'
$cfg.Passphrase = '__PASS__'
AwaitAct ($mgr.ConfigureAccessPointAsync($cfg))
$r = AwaitOp ($mgr.StartTetheringAsync()) ([Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult])
Write-Output ('RESULT|' + $r.Status + '|' + $r.AdditionalErrorMessage)
"""

_PS_STOP = _PS_HEADER + r"""
if ($mgr.TetheringOperationalState -eq 1) { $r = AwaitOp ($mgr.StopTetheringAsync()) ([Windows.Networking.NetworkOperators.NetworkOperatorTetheringOperationResult]); Write-Output ('RESULT|' + $r.Status + '|') } else { Write-Output 'RESULT|Success|already off' }
"""

# Hosted-network adapters get no DHCP unless Internet Connection Sharing is on.
_PS_ICS = r"""
$ErrorActionPreference = 'Stop'
$m = New-Object -ComObject HNetCfg.HNetShare
$hosted = $null; $pub = $null; $cands = @()
foreach ($c in $m.EnumEveryConnection) {
  $p = $m.NetConnectionProps.Invoke($c)
  $cfg = $m.INetSharingConfigurationForINetConnection.Invoke($c)
  if ($cfg.SharingEnabled) { $cfg.DisableSharing() }
  if ($p.DeviceName -like '*Hosted Network*') { $hosted = $c }
  elseif ($p.Status -eq 2 -and $p.DeviceName -notlike '*Loopback*' -and $p.DeviceName -notlike '*Virtual*') {
    $cands += ,@($c, $p)
  }
}
if (-not $hosted) { Write-Output 'ICS|NOHOSTED|Hosted network adapter not found'; exit 0 }
if ($cands.Count -eq 0) { Write-Output 'ICS|NOPUBLIC|No connected network to share from'; exit 0 }
$pick = $cands | Where-Object { $_[1].Name -match 'Wi-?Fi|Wireless' } | Select-Object -First 1
if (-not $pick) { $pick = $cands[0] }
$m.INetSharingConfigurationForINetConnection.Invoke($pick[0]).EnableSharing(0)
$m.INetSharingConfigurationForINetConnection.Invoke($hosted).EnableSharing(1)
Write-Output ('ICS|OK|shared from ' + $pick[1].Name)
"""

_HINTS = {
    "NOPROFILE": "Connect the PC to WiFi/Ethernet once, then click the hotspot status to retry.",
    "WIFIDEVICEOFF": "Turn the WiFi radio on (check the Toughbook wireless switch / Airplane mode).",
    "ENTITLEMENTCHECKFAILURE": "Hotspot is blocked by this PC's carrier/policy settings.",
    "UNKNOWNFAILURE": "The WiFi driver refused to host. Update the WiFi driver or use a USB WiFi adapter.",
    "BLUETOOTHDEVICEOFF": "Bluetooth is off.",
}


class HotspotManager:
    """Non-blocking start/stop. Reports to on_status(msg, ok)."""

    def __init__(self, on_status=None):
        self.on_status = on_status or (lambda msg, ok: None)
        self._active = False
        self.log = []                      # human-readable attempt log
        self._lock = threading.Lock()

    def start(self):
        threading.Thread(target=self._start, daemon=True).start()

    def stop(self):
        threading.Thread(target=self._stop, daemon=True).start()

    def is_active(self) -> bool:
        return self._active

    def log_text(self) -> str:
        return "\n".join(self.log) or "No attempts yet."

    # ── helpers ───────────────────────────────────────────────────
    def _note(self, s):
        self.log.append(s)
        print(f"[HOTSPOT] {s}")

    def _run(self, cmd, timeout=40):
        try:
            r = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()
        except subprocess.TimeoutExpired:
            return -1, "", "Timed out"
        except Exception as e:
            return -1, "", str(e)

    def _ps(self, script):
        script = script.replace("__SSID__", SSID).replace("__PASS__", PASSWORD)
        return self._run(["powershell", "-NoProfile", "-NonInteractive",
                          "-ExecutionPolicy", "Bypass", "-Command", script])

    def _ok(self):
        self._active = True
        self.on_status(f"Hotspot ON  {SSID}", True)
        self._note(f"Hotspot active. SSID={SSID}  password={PASSWORD}  URL={BACKUP_URL}")
        try:
            from core import captive
            captive.start()
        except Exception as e:
            self._note(f"Captive portal not started: {e}")

    @staticmethod
    def _is_admin():
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    # ── start ─────────────────────────────────────────────────────
    def _start(self):
        with self._lock:
            self.log = []
            self.on_status("Starting hotspot…", True)

            # 1) Windows Mobile Hotspot
            code, out, err = self._ps(_PS_START)
            line = next((l for l in out.splitlines() if l.startswith("RESULT|")), "")
            self._note(f"Mobile Hotspot: exit={code} out={out!r} err={err!r}")
            if line:
                _, status, msg = (line.split("|", 2) + ["", ""])[:3]
                if status == "Success":
                    self._ok()
                    return
                hint = _HINTS.get(status.upper(), msg)
                self._note(f"Mobile Hotspot status: {status} {msg} — {hint}")
                last = f"{status}: {hint}"
            else:
                last = err or "PowerShell gave no result"

            # 1b) Regular user: ask the one-time-installed SYSTEM task to start it
            if not self._is_admin():
                code, out, err = self._run(["schtasks", "/run", "/tn", TASK_NAME])
                self._note(f"Scheduled task '{TASK_NAME}': exit={code} out={out!r} err={err!r}")
                if code == 0:
                    import time
                    for _ in range(15):
                        time.sleep(2)
                        _, st, _ = self._run(["netsh", "wlan", "show", "hostednetwork"])
                        if any("status" in l.lower() and "started" in l.lower() for l in st.splitlines()):
                            self._ok()
                            return
                    self._note("Task ran but hotspot did not start. See C:\\ProgramData\\MeetingVoting\\hotspot.log")
                    last = "hotspot task ran but did not start"
                else:
                    self._note("Hotspot is not set up on this PC. An administrator must run "
                               "hotspot-setup\\install.bat once.")
                    self._active = False
                    self.on_status("Hotspot not set up (click)", False)
                    return

            # 2) netsh hostednetwork (needs admin + driver support)
            _, drv, _ = self._run(["netsh", "wlan", "show", "drivers"])
            supported = any("hosted network supported" in l.lower() and "yes" in l.lower()
                            for l in drv.splitlines())
            admin = self._is_admin()
            self._note(f"Driver reports hosted network supported: {supported}; running as admin: {admin}")
            if supported and not admin:
                self._active = False
                self.on_status("Hotspot needs Administrator (click)", False)
                self._note("Close the app and start it again with right-click > Run as administrator.")
                return
            if supported:
                self._run(["netsh", "wlan", "set", "hostednetwork", "mode=allow",
                           f"ssid={SSID}", f"key={PASSWORD}"])
                code, out, err = self._run(["netsh", "wlan", "start", "hostednetwork"])
                self._note(f"netsh start: exit={code} out={out!r} err={err!r}")
                if code == 0:
                    # give Windows a moment to bring the virtual adapter up, then share
                    import time; time.sleep(3)
                    c2, o2, e2 = self._ps(_PS_ICS)
                    self._note(f"ICS: exit={c2} out={o2!r} err={e2!r}")
                    if "ICS|OK" in o2:
                        self._ok()
                        return
                    self._note("Hotspot started but connection sharing failed, so phones "
                               "would not get an address.")
                    last = o2 or e2 or last

            self._active = False
            self.on_status("Hotspot FAILED (click for details)", False)
            self._note("Hotspot could not be started. The system still works with ESP32 hardware; "
                       "for backup voting put both PCs on the same WiFi/LAN and use "
                       "http://<display-pc-ip>:5000/backup")

    # ── stop ──────────────────────────────────────────────────────
    def _stop(self):
        code, out, err = self._ps(_PS_STOP)
        self._run(["netsh", "wlan", "stop", "hostednetwork"])
        self._active = False
        self._note(f"Stop: exit={code} out={out!r} err={err!r}")
        self.on_status("Hotspot stopped", True)
