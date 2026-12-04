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

import subprocess
import threading

SSID     = "MeetingVoting"
PASSWORD = "meeting2024"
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

            # 2) netsh hostednetwork (needs admin + driver support)
            _, drv, _ = self._run(["netsh", "wlan", "show", "drivers"])
            supported = any("hosted network supported" in l.lower() and "yes" in l.lower()
                            for l in drv.splitlines())
            self._note(f"Driver reports hosted network supported: {supported}")
            if supported:
                self._run(["netsh", "wlan", "set", "hostednetwork", "mode=allow",
                           f"ssid={SSID}", f"key={PASSWORD}"])
                code, out, err = self._run(["netsh", "wlan", "start", "hostednetwork"])
                self._note(f"netsh start: exit={code} out={out!r} err={err!r}")
                if code == 0:
                    self._ok()
                    return
                last = (err or out or last)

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
