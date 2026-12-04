"""
Meeting Voting System v2.0
Designed by Johnathan Evans

DisplayBrowser.exe
──────────────────
Embeds the existing display.html inside a native window using pywebview.
Looks identical to the HTML/CSS browser version but runs completely standalone —
no Chrome or Edge required.

Architecture:
  - pywebview MUST run on the main thread (OS requirement)
  - Flask server, serial listener, and hotspot run in background threads
  - Status is printed to console and shown in the webview page itself
"""

import sys
import os
import json
import threading
import time

# Add parent dir to path so we can import core modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core.state_manager   import StateManager
from core.server          import create_server
from core.serial_listener import SerialListener
from core.hotspot         import HotspotManager

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DISPLAY_DIR = os.path.join(BASE_DIR, '..', 'display')
CFG_PATH    = os.path.join(BASE_DIR, 'display_browser_config.json')


def load_cfg():
    try:
        with open(CFG_PATH) as f: return json.load(f)
    except: return {}

def save_cfg(d):
    try:
        with open(CFG_PATH, 'w') as f: json.dump(d, f, indent=2)
    except: pass


def main():
    try:
        import webview
    except ImportError:
        print("ERROR: pywebview not installed.")
        print("Run:  pip install pywebview")
        input("Press Enter to exit.")
        return

    cfg        = load_cfg()
    state_mgr  = StateManager()
    app_server = None

    # ── COM port picker window (shown if auto-detect fails) ───────
    # We use a small webview page for this rather than Tkinter,
    # since pywebview owns the main thread.
    port_selected = threading.Event()
    selected_port = [None]   # list so closure can mutate it

    # ── Serial listener ───────────────────────────────────────────
    def on_serial_message(msg: dict):
        t    = msg.get('type', '')
        seat = msg.get('seat', 0)
        mac  = msg.get('mac', '')

        # Register/heartbeat on every message — not just first contact
        if app_server and t in ('vote', 'chair', 'timer', 'device'):
            if mac:
                device_id = mac
            elif t in ('vote', 'chair'):
                device_id = f"espnow-seat{seat}"
            elif t == 'timer':
                device_id = 'espnow-timer'
            else:
                device_id = msg.get('mac', f"esp-{seat}")
            dtype  = ('chair'  if t == 'chair' or (t == 'vote' and str(seat) == '3')
                      else 'timer' if t == 'timer'
                      else msg.get('device_type', 'seat'))
            action = msg.get('action', '') if t in ('vote', 'chair', 'timer') else ''
            app_server.register_device(
                device_id = device_id,
                dtype     = dtype,
                seat      = seat,
                ip        = 'ESPNow',
                firmware  = 'v2.0',
                action    = action or None,
            )

        if t == 'vote':
            state_mgr.handle_action({
                'type': 'vote', 'seat': str(seat),
                'action': msg.get('action', '')})
        elif t == 'chair':
            state_mgr.handle_action({
                'type': 'secretary', 'action': msg.get('action', '')})
        elif t == 'timer':
            state_mgr.handle_action({
                'type': 'timer', 'action': msg.get('action', ''),
                'multiplier': msg.get('multiplier', 1)})

    def on_serial_connected(port):
        cfg['com_port'] = port
        save_cfg(cfg)
        print(f"[SERIAL] Connected on {port}")

    def on_serial_disconnected():
        print("[SERIAL] Disconnected — reconnecting...")

    def on_port_needed(ports):
        print(f"[SERIAL] Auto-detect failed. Available ports:")
        for i, (p, desc) in enumerate(ports):
            print(f"  [{i}] {p}  {desc}")
        # Port selection is handled via the webview JS API below
        selected_port[0] = None
        port_selected.clear()

    serial = SerialListener(
        on_message      = on_serial_message,
        on_connected    = on_serial_connected,
        on_disconnected = on_serial_disconnected,
        on_port_needed  = on_port_needed,
        saved_port      = cfg.get('com_port'),
    )

    # ── Hotspot ───────────────────────────────────────────────────
    hotspot = HotspotManager(
        on_status=lambda msg, ok: print(f"[HOTSPOT] {'OK' if ok else 'WARN'}: {msg}")
    )

    # ── Flask server (background thread) ─────────────────────────
    server_ready = threading.Event()

    def start_server():
        nonlocal app_server
        display_dir = os.path.abspath(DISPLAY_DIR)
        app, socketio = create_server(state_mgr, display_dir)
        app_server = app
        server_ready.set()
        print(f"[SERVER] Starting on 0.0.0.0:5000")
        app.run_server(host='0.0.0.0', port=5000)

    threading.Thread(target=start_server, daemon=True).start()
    hotspot.start()
    serial.start()

    # Wait for Flask to be ready before opening the webview
    print("[DISPLAY] Waiting for server to start...")
    server_ready.wait(timeout=15)
    time.sleep(0.5)   # small extra delay to ensure Flask is fully bound

    # ── pywebview window (MAIN THREAD) ────────────────────────────
    w = cfg.get('win_width', 1280)
    h = cfg.get('win_height', 420)

    print(f"[DISPLAY] Opening display window ({w}x{h})")

    win = webview.create_window(
        title     = f'Meeting Voting System {VERSION}',
        url       = 'http://127.0.0.1:5000/',
        width     = w,
        height    = h,
        resizable = True,
        frameless = False,
        # Expose Python functions to JavaScript for COM port selection
        js_api    = _JsApi(serial, cfg, save_cfg),
    )

    def on_closed():
        hotspot.stop()
        serial.stop()
        cfg['win_width']  = win.width
        cfg['win_height'] = win.height
        save_cfg(cfg)
        print("[DISPLAY] Window closed. Shutting down.")
        os._exit(0)

    win.events.closed += on_closed

    # webview.start() BLOCKS until the window is closed — must be on main thread
    webview.start(debug=False)


class _JsApi:
    """
    Exposes Python methods to the webview JavaScript context.
    Used for COM port selection from within the display page.
    """
    def __init__(self, serial, cfg, save_cfg_fn):
        self._serial    = serial
        self._cfg       = cfg
        self._save_cfg  = save_cfg_fn

    def get_ports(self):
        """Called from JS to get list of available COM ports."""
        return [{'port': p, 'desc': desc}
                for p, desc in SerialListener.list_ports()]

    def select_port(self, port: str):
        """Called from JS when user picks a port."""
        print(f"[SERIAL] Manual port selected: {port}")
        self._cfg['com_port'] = port
        self._save_cfg(self._cfg)
        self._serial.select_port(port)
        return {'status': 'ok', 'port': port}

    def get_serial_status(self):
        """Called from JS to check if serial is connected."""
        return {
            'connected': self._serial.is_connected(),
            'port':      self._serial.get_port(),
        }


if __name__ == '__main__':
    main()
