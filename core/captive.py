"""
core/captive.py — best-effort captive portal for the backup hotspot.

Phones that join the hotspot probe a "is there internet?" URL. If we answer
those probes with a redirect, the phone pops up the backup page by itself.
That needs two things on the hotspot address (192.168.137.1):
  * a DNS answer for every name  -> this address
  * an HTTP server on port 80    -> redirect to the backup page
Both are optional: if a port is busy (Windows' own hotspot DNS often owns
port 53) we just skip it and the manual URL still works.
"""
import socket
import struct
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from core.hotspot import HOTSPOT_IP, BACKUP_URL

_started = False


class _Redirect(BaseHTTPRequestHandler):
    def _go(self):
        self.send_response(302)
        self.send_header("Location", BACKUP_URL)
        self.send_header("Content-Length", "0")
        self.end_headers()
    do_GET = do_POST = do_HEAD = _go
    def log_message(self, *a):
        pass


def _http():
    try:
        ThreadingHTTPServer(("0.0.0.0", 80), _Redirect).serve_forever()
    except Exception as e:
        print(f"[CAPTIVE] Port 80 unavailable ({e}) — no automatic popup via HTTP")


def _dns():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind((HOTSPOT_IP, 53))
    except Exception as e:
        print(f"[CAPTIVE] DNS port 53 unavailable ({e}) — no DNS redirect")
        return
    ip = socket.inet_aton(HOTSPOT_IP)
    while True:
        try:
            data, addr = s.recvfrom(512)
            if len(data) < 12:
                continue
            i = 12
            while i < len(data) and data[i] != 0:
                i += data[i] + 1
            qend = i + 5
            qtype = struct.unpack("!H", data[i + 1:i + 3])[0]
            head = data[:2] + b"\x81\x80" + data[4:6]
            if qtype == 1:      # A record -> us
                resp = head + b"\x00\x01\x00\x00\x00\x00" + data[12:qend] + \
                       b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + ip
            else:               # anything else -> empty answer
                resp = head + b"\x00\x00\x00\x00\x00\x00" + data[12:qend]
            s.sendto(resp, addr)
        except Exception:
            continue


def start():
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_http, daemon=True).start()
    threading.Thread(target=_dns, daemon=True).start()
