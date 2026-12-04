"""
Meeting Voting System v2.0
Designed by Johnathan Evans

core/hotspot.py
───────────────
Manages the Windows Mobile Hotspot using netsh commands.
No extra libraries required — netsh is built into every Windows install.

The hotspot allows Control.exe on other laptops to connect
and act as backup voters/secretary if ESP32 hardware is unavailable.
"""

import subprocess
import threading
import time

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

SSID     = "MeetingVoting"
PASSWORD = "meeting2024"


class HotspotManager:
    """
    Starts and stops the Windows Mobile Hotspot via netsh.
    Non-blocking — all operations run in background threads.
    Calls on_status(status_str, ok:bool) to report back to UI.
    """

    def __init__(self, on_status=None):
        self.on_status = on_status or (lambda msg, ok: None)
        self._active   = False

    # ── Public API ────────────────────────────────────────────────
    def start(self):
        """Start hotspot in background thread."""
        threading.Thread(target=self._start, daemon=True).start()

    def stop(self):
        """Stop hotspot in background thread."""
        threading.Thread(target=self._stop, daemon=True).start()

    def is_active(self) -> bool:
        return self._active

    # ── Internal ──────────────────────────────────────────────────
    def _run(self, cmd: list) -> tuple[int, str, str]:
        """Run a command, return (returncode, stdout, stderr)."""
        try:
            r = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            )
            return r.returncode, r.stdout.strip(), r.stderr.strip()
        except subprocess.TimeoutExpired:
            return -1, "", "Timeout"
        except Exception as e:
            return -1, "", str(e)

    def _start(self):
        self.on_status("Starting hotspot…", True)

        # Step 1: configure the hosted network
        code, out, err = self._run([
            "netsh", "wlan", "set", "hostednetwork",
            "mode=allow",
            f"ssid={SSID}",
            f"key={PASSWORD}"
        ])
        if code != 0:
            # netsh wlan hostednetwork may not be available on all systems.
            # Try the newer Mobile Hotspot approach via PowerShell.
            self._start_via_powershell()
            return

        # Step 2: start it
        code, out, err = self._run(["netsh", "wlan", "start", "hostednetwork"])
        if code == 0:
            self._active = True
            self.on_status(f"Hotspot active — SSID: {SSID}", True)
            print(f"[HOTSPOT] Started. SSID={SSID}")
        else:
            self.on_status(f"Hotspot failed: {err or out}", False)
            print(f"[HOTSPOT] Start failed: {err or out}")
            # Fallback attempt
            self._start_via_powershell()

    def _start_via_powershell(self):
        """
        Fallback: use PowerShell to enable Windows Mobile Hotspot.
        Works on Windows 10/11 where netsh hostednetwork is disabled.
        """
        ps_script = f"""
$connectionProfile = [Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime]::GetInternetConnectionProfile()
$tetheringManager = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]::CreateFromConnectionProfile($connectionProfile)
$config = $tetheringManager.GetCurrentAccessPointConfiguration()
$config.Ssid = "{SSID}"
$config.Passphrase = "{PASSWORD}"
$tetheringManager.ConfigureAccessPointAsync($config)
$tetheringManager.StartTetheringAsync()
"""
        code, out, err = self._run([
            "powershell", "-NoProfile", "-NonInteractive",
            "-Command", ps_script
        ])
        if code == 0:
            self._active = True
            self.on_status(f"Hotspot active — SSID: {SSID}", True)
            print(f"[HOTSPOT] Started via PowerShell. SSID={SSID}")
        else:
            self._active = False
            self.on_status("Hotspot unavailable — Control.exe can still connect via existing network", False)
            print(f"[HOTSPOT] PowerShell fallback failed: {err or out}")
            print("[HOTSPOT] System will work without hotspot if both PCs are on the same network.")

    def _stop(self):
        code, out, err = self._run(["netsh", "wlan", "stop", "hostednetwork"])
        self._active = False
        if code == 0:
            self.on_status("Hotspot stopped", True)
            print("[HOTSPOT] Stopped.")
        else:
            # Try PowerShell stop
            ps_script = """
$connectionProfile = [Windows.Networking.Connectivity.NetworkInformation,Windows.Networking.Connectivity,ContentType=WindowsRuntime]::GetInternetConnectionProfile()
$tetheringManager = [Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager,Windows.Networking.NetworkOperators,ContentType=WindowsRuntime]::CreateFromConnectionProfile($connectionProfile)
$tetheringManager.StopTetheringAsync()
"""
            self._run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script])
            self.on_status("Hotspot stopped", True)
