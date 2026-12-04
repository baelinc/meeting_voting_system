"""
Meeting Voting System v2.0
Designed by Johnathan Evans

core/discovery.py
─────────────────
UDP broadcast auto-discovery for Control.exe.
Sends MEETING_DISCOVER to the broadcast address,
waits for Display.exe to reply with its IP.
Used by Control.exe on startup to find Display.exe
without the user having to type an IP address.
"""

import socket
import threading
import time

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

DISCOVERY_PORT   = 5001
DISCOVERY_MAGIC  = b"MEETING_DISCOVER"
DISCOVERY_PREFIX = "MEETING_SERVER:"

# Common broadcast addresses to try
BROADCAST_ADDRS = [
    "255.255.255.255",
    "192.168.137.255",   # Windows hotspot default subnet
    "192.168.1.255",
    "10.42.0.255",
]


def discover_server(timeout: float = 3.0, retries: int = 3,
                    status_callback=None) -> str | None:
    """
    Broadcast on the LAN and return the first server IP found.
    Returns IP string or None.
    status_callback(msg) called with progress updates.
    """
    log = status_callback or (lambda m: None)
    log("Broadcasting on local network…")

    found_ip = None
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(timeout / retries)

    try:
        sock.bind(("", 0))
        for attempt in range(retries):
            log(f"Searching… (attempt {attempt + 1}/{retries})")
            for bcast in BROADCAST_ADDRS:
                try:
                    sock.sendto(DISCOVERY_MAGIC, (bcast, DISCOVERY_PORT))
                except Exception:
                    pass
            try:
                data, addr = sock.recvfrom(256)
                msg = data.decode(errors="ignore").strip()
                if msg.startswith(DISCOVERY_PREFIX):
                    parts    = msg[len(DISCOVERY_PREFIX):].split(":")
                    found_ip = parts[0]
                    log(f"Found server at {found_ip}")
                    break
            except socket.timeout:
                continue
    except Exception as e:
        log(f"Discovery error: {e}")
    finally:
        sock.close()

    return found_ip


class AutoDiscovery:
    """
    Runs discovery in a background thread.
    Calls on_found(ip) or on_failed(port_list) when done.
    """

    def __init__(self, on_found, on_failed, saved_ip=None):
        self.on_found  = on_found
        self.on_failed = on_failed
        self.saved_ip  = saved_ip
        self._thread   = None

    def start(self, status_callback=None):
        self._thread = threading.Thread(
            target=self._run,
            args=(status_callback,),
            daemon=True
        )
        self._thread.start()

    def _run(self, status_callback):
        log = status_callback or (lambda m: None)

        # Try saved IP first
        if self.saved_ip:
            log(f"Trying saved IP: {self.saved_ip}…")
            if self._test_ip(self.saved_ip):
                log(f"Connected to {self.saved_ip}")
                self.on_found(self.saved_ip)
                return

        # Auto-discover via UDP broadcast
        ip = discover_server(timeout=4.0, retries=3, status_callback=log)
        if ip:
            self.on_found(ip)
        else:
            log("No server found — enter IP manually")
            self.on_failed()

    @staticmethod
    def _test_ip(ip: str) -> bool:
        """Quick check that the server at ip:5000 is reachable."""
        import urllib.request
        try:
            urllib.request.urlopen(
                f"http://{ip}:5000/api/state", timeout=2
            )
            return True
        except Exception:
            return False
