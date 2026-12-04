"""
Meeting Voting System v2.0
Designed by Johnathan Evans

core/serial_listener.py
───────────────────────
Manages the USB serial connection to the ESP32 master.

Detection strategy for ESP32-S2 Mini (USB CDC):
  - Opening the COM port triggers an ESP32 reboot
  - We wait up to 8 seconds for the master to boot and send its handshake
  - We do NOT flush the buffer or send a handshake byte first — we just
    listen for the master's own startup handshake JSON line
  - If no handshake arrives, we then send 0x4D to request one
  - This handles both fresh-boot and already-running scenarios
"""

import json
import threading
import time
import serial
import serial.tools.list_ports

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

BAUD_RATE        = 115200
HANDSHAKE_BYTE   = b"M"
HANDSHAKE_MAGIC  = "MeetingMaster"
BOOT_WAIT_S      = 6.0   # time to wait for ESP32 to boot after port open
HANDSHAKE_WAIT_S = 4.0   # extra time after sending handshake byte
RECONNECT_DELAY  = 3.0


class SerialListener:
    """
    Connects to the ESP32 master over USB serial.
    Calls on_message(dict) for every valid JSON line received.
    Calls on_connected(port) / on_disconnected() on state changes.
    Calls on_port_needed(port_list) if auto-detect fails.
    """

    def __init__(self,
                 on_message,
                 on_connected    = None,
                 on_disconnected = None,
                 on_port_needed  = None,
                 saved_port      = None):
        self.on_message      = on_message
        self.on_connected    = on_connected    or (lambda p: None)
        self.on_disconnected = on_disconnected or (lambda: None)
        self.on_port_needed  = on_port_needed  or (lambda ports: None)

        self._port        = None
        self._serial      = None
        self._running     = False
        self._saved_port  = saved_port
        self._manual_port = None
        self._thread      = None

    # ── Public API ────────────────────────────────────────────────
    def start(self):
        self._running = True
        self._thread  = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._serial and self._serial.is_open:
            try: self._serial.close()
            except: pass

    def select_port(self, port: str):
        self._manual_port = port
        if self._serial and self._serial.is_open:
            try: self._serial.close()
            except: pass

    def get_port(self) -> str:
        return self._port or ""

    def is_connected(self) -> bool:
        return self._serial is not None and self._serial.is_open

    def write_line(self, line: str):
        """Send a JSON line to the master ESP32 via serial."""
        try:
            if self._serial and self._serial.is_open:
                self._serial.write((line.strip() + '\n').encode('utf-8'))
        except Exception:
            pass

    @staticmethod
    def list_ports():
        return [(p.device, p.description)
                for p in serial.tools.list_ports.comports()]

    # ── Detection ─────────────────────────────────────────────────
    def _try_port(self, port: str) -> bool:
        """
        Attempt to connect to master on a specific port.
        Returns True and leaves self._serial open if successful.

        For ESP32-S2 Mini (USB CDC):
          - Opening the port triggers a reboot — we wait for the
            startup handshake the master sends on its own
          - If no handshake arrives during boot wait, we then send
            the handshake byte to request one (handles already-running case)
          - Never flush the buffer — the startup handshake is in there
        """
        print(f"[SERIAL] Trying {port}...")
        try:
            s = serial.Serial(
                port,
                BAUD_RATE,
                timeout      = 0.1,   # non-blocking reads
                write_timeout = 2.0,
            )

            # Phase 1: listen for the master's own startup handshake
            # The S2 Mini reboots when we open the port, so we just wait
            print(f"[SERIAL]   Waiting for boot handshake ({BOOT_WAIT_S}s)...")
            deadline = time.time() + BOOT_WAIT_S
            while time.time() < deadline:
                if s.in_waiting:
                    raw = s.readline()
                    line = raw.decode(errors="ignore").strip()
                    if line:
                        print(f"[SERIAL]   RX: {line}")
                        try:
                            data = json.loads(line)
                            if HANDSHAKE_MAGIC in str(data.get("device", "")):
                                print(f"[SERIAL] Master found on {port} (boot handshake)")
                                self._serial = s
                                return True
                        except json.JSONDecodeError:
                            pass  # debug output from ESP32, keep waiting
                time.sleep(0.05)

            # Phase 2: master didn't reboot (already running) — request handshake
            print(f"[SERIAL]   No boot handshake, requesting one...")
            try:
                s.write(HANDSHAKE_BYTE)
            except serial.SerialException:
                s.close()
                return False

            deadline = time.time() + HANDSHAKE_WAIT_S
            while time.time() < deadline:
                if s.in_waiting:
                    raw = s.readline()
                    line = raw.decode(errors="ignore").strip()
                    if line:
                        print(f"[SERIAL]   RX: {line}")
                        try:
                            data = json.loads(line)
                            if HANDSHAKE_MAGIC in str(data.get("device", "")):
                                print(f"[SERIAL] Master found on {port} (requested handshake)")
                                self._serial = s
                                return True
                        except json.JSONDecodeError:
                            pass
                time.sleep(0.05)

            s.close()
            print(f"[SERIAL]   No response from {port}")
            return False

        except (serial.SerialException, OSError) as e:
            print(f"[SERIAL]   {port} error: {e}")
            return False

    def _detect_master(self) -> str | None:
        """
        Scan ports in priority order (saved/manual first).
        Returns port name if master found, else None.
        """
        priority = []
        if self._manual_port:
            priority.append(self._manual_port)
        if self._saved_port and self._saved_port != self._manual_port:
            priority.append(self._saved_port)

        all_ports  = [p.device for p in serial.tools.list_ports.comports()]
        check_list = priority + [p for p in all_ports if p not in priority]

        if not check_list:
            print("[SERIAL] No COM ports found at all.")
            return None

        print(f"[SERIAL] Checking ports: {check_list}")

        for port in check_list:
            if self._try_port(port):
                return port

        return None

    # ── Main loop ─────────────────────────────────────────────────
    def _run_loop(self):
        while self._running:
            print("[SERIAL] Scanning for ESP32 master...")
            port = self._detect_master()

            if not port:
                ports = SerialListener.list_ports()
                print(f"[SERIAL] Auto-detect failed. Available: {[p for p,_ in ports]}")
                self.on_port_needed(ports)
                # Wait for manual port selection
                while self._running and not self._manual_port:
                    time.sleep(0.5)
                if not self._running:
                    break
                continue

            self._port = port
            self.on_connected(port)
            print(f"[SERIAL] Connected and reading on {port}")

            # ── Reading loop ──────────────────────────────────────
            try:
                while self._running and self._serial and self._serial.is_open:
                    if self._manual_port and self._manual_port != self._port:
                        break  # port change requested

                    if self._serial.in_waiting:
                        raw  = self._serial.readline()
                        line = raw.decode(errors="ignore").strip()
                        if line:
                            self._process_line(line)
                    else:
                        time.sleep(0.01)

            except (serial.SerialException, OSError) as e:
                print(f"[SERIAL] Connection lost: {e}")
            finally:
                try:
                    if self._serial:
                        self._serial.close()
                except: pass
                self._serial = None
                self._port   = None
                self.on_disconnected()

            if self._running:
                print(f"[SERIAL] Reconnecting in {RECONNECT_DELAY}s...")
                time.sleep(RECONNECT_DELAY)

    # ── Line processing ───────────────────────────────────────────
    def _process_line(self, line: str):
        try:
            data     = json.loads(line)
            msg_type = data.get("type", "")

            # These are informational only — don't forward to state manager
            if msg_type in ("ping", "handshake", "keepalive", "status", "debug"):
                print(f"[SERIAL] (info) {line}")
                return

            print(f"[SERIAL] ← {line}")
            self.on_message(data)

        except json.JSONDecodeError:
            if line:
                print(f"[SERIAL] (raw) {line}")
