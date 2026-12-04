"""
Meeting Voting System v2.0
Designed by Johnathan Evans

Control.exe
───────────
Secretary, Timer Keeper, Voter, and Diagnostic panels.
Connects to Display.exe over WiFi (auto-discovers via UDP broadcast).
If hardware ESP32 devices are unavailable, voter panels can be used
as software replacements over WiFi.
"""

import sys, os, json, threading, time
import tkinter as tk
from tkinter import ttk

# Add parent to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from core.discovery import AutoDiscovery

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(BASE_DIR, 'control_config.json')

def load_cfg():
    try:
        with open(CFG_PATH) as f: return json.load(f)
    except: return {}

def save_cfg(d):
    try:
        with open(CFG_PATH, 'w') as f: json.dump(d, f, indent=2)
    except: pass

# ── Import the existing panels from v1 meeting_app ────────────────
# Rather than rewrite everything, we import the panel classes from
# the existing codebase and point them at the discovered IP.
# The panels are unchanged — they just talk to Display.exe's server
# instead of a Raspberry Pi.

# Re-use all the existing role panel code
import urllib.request, urllib.error

DARK   = '#08090d'; PANEL  = '#0f1117'; BORDER = '#1c2130'
TEXT   = '#f0f2f7'; SUB    = '#6b7589'; ACCENT = '#d4a843'
FOR    = '#1fbe5a'; AGAINST = '#e63b3b'; TIMER  = '#22d3ee'
MOTION = '#f0a000'; VOTE   = '#3a7ef5'

def http_get(url, timeout=3):
    try:
        req = urllib.request.Request(url, headers={'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except: return None

def http_post(url, data=None, timeout=3):
    try:
        body = json.dumps(data or {}).encode()
        req  = urllib.request.Request(url, data=body, method='POST',
                                      headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except: return None


class ControlApp(tk.Tk):
    """
    Main window. Shows connection screen first, then role select.
    All role panels are imported from the existing codebase.
    """

    def __init__(self):
        super().__init__()
        self.cfg = load_cfg()
        self.title(f'Meeting Voting System {VERSION} — Control')
        self.configure(bg=DARK)
        self.resizable(True, True)
        self.minsize(480, 560)
        W, H = 520, 660
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f'{W}x{H}+{(sw-W)//2}+{(sh-H)//2}')

        self._server_ip     = self.cfg.get('server_ip', '')
        self._current_frame = None
        self._show_connect()

    def _swap(self, frame):
        if self._current_frame:
            self._current_frame.pack_forget()
        self._current_frame = frame
        frame.pack(fill='both', expand=True)

    # ── Connection screen ─────────────────────────────────────────
    def _show_connect(self):
        frame = tk.Frame(self, bg=DARK)
        frame.pack(fill='both', expand=True)
        self._current_frame = frame

        tk.Label(frame, text='MEETING VOTING SYSTEM',
                 bg=DARK, fg=ACCENT, font=('Helvetica', 18, 'bold')
                 ).pack(pady=(32, 2))
        tk.Label(frame, text=f'Control  {VERSION}  ·  {AUTHOR}',
                 bg=DARK, fg=SUB, font=('Helvetica', 9)).pack(pady=(0, 28))

        tk.Label(frame, text='Connecting to Display.exe…',
                 bg=DARK, fg=SUB, font=('Helvetica', 11)).pack()

        self._conn_status = tk.Label(frame, text='Broadcasting on network…',
                                      bg=DARK, fg=SUB, font=('Helvetica', 10))
        self._conn_status.pack(pady=(8, 0))

        # Manual IP entry (shown if auto-detect fails)
        self._ip_frame = tk.Frame(frame, bg=DARK)
        tk.Label(self._ip_frame, text='Display.exe IP Address:',
                 bg=DARK, fg=SUB, font=('Helvetica', 10)).pack(anchor='w', padx=32)
        self._ip_var = tk.StringVar(value=self._server_ip)
        ip_row = tk.Frame(self._ip_frame, bg=DARK)
        ip_row.pack(fill='x', padx=32, pady=(4, 0))
        tk.Entry(ip_row, textvariable=self._ip_var,
                 bg='#0a0c10', fg=TEXT, insertbackground=TEXT,
                 relief='flat', font=('Helvetica', 13),
                 highlightthickness=1, highlightbackground=BORDER,
                 highlightcolor=ACCENT).pack(side='left', fill='x', expand=True, ipady=7)
        tk.Button(ip_row, text='Connect',
                  bg=ACCENT, fg='#000', relief='flat', cursor='hand2',
                  font=('Helvetica', 11, 'bold'), padx=12,
                  command=self._manual_connect).pack(side='right', padx=(8, 0), ipady=7)

        tk.Button(frame, text='🔍 Search Again',
                  bg=PANEL, fg=TIMER, relief='flat', cursor='hand2',
                  font=('Helvetica', 10, 'bold'),
                  highlightthickness=1, highlightbackground=TIMER,
                  command=self._start_discover).pack(pady=(16, 0), padx=32, fill='x')

        # Start auto-discovery
        self.after(300, self._start_discover)

    def _start_discover(self):
        self._conn_status.config(text='Searching for Display.exe…', fg=SUB)
        discovery = AutoDiscovery(
            on_found  = self._on_found,
            on_failed = self._on_failed,
            saved_ip  = self._server_ip,
        )
        discovery.start(status_callback=lambda m: self.after(
            0, lambda: self._conn_status.config(text=m, fg=SUB)))

    def _on_found(self, ip):
        self._server_ip = ip
        self.cfg['server_ip'] = ip
        save_cfg(self.cfg)
        self.after(0, self._show_role_select)

    def _on_failed(self):
        self.after(0, lambda: [
            self._conn_status.config(
                text='Not found — enter IP manually or click Search Again', fg=AGAINST),
            self._ip_frame.pack(fill='x', pady=(16, 0))
        ])

    def _manual_connect(self):
        ip = self._ip_var.get().strip()
        if ip:
            self._on_found(ip)

    # ── Role select ───────────────────────────────────────────────
    def _show_role_select(self):
        # Reuse the existing RoleSelectFrame from v1 meeting_app
        # but without the Display and with auto-discovered IP pre-filled
        from meeting_app_panels import RoleSelectFrame
        frame = RoleSelectFrame(self, self._on_role)
        frame.set_ip(self._server_ip)
        self._swap(frame)
        self._role_frame = frame

    def _on_role(self, role):
        ip = self._role_frame.get_ip().strip()
        if not ip:
            return
        self._server_ip = ip
        self.cfg['server_ip'] = ip
        save_cfg(self.cfg)

        from meeting_app_panels import (
            SecretaryPanel, TimerKeeperPanel,
            SeatSelectFrame, VoterPanel, DiagnosticPanel
        )

        if role == 'secretary':
            self._swap(SecretaryPanel(self, ip, self._show_role_select))
        elif role == 'timer':
            self._swap(TimerKeeperPanel(self, ip, self._show_role_select))
        elif role == 'voter':
            frame = SeatSelectFrame(self, ip,
                                    on_select=lambda d: self._on_seat(ip, d),
                                    on_back=self._show_role_select)
            self._swap(frame)
        elif role == 'diagnostic':
            self._swap(DiagnosticPanel(self, ip, self._show_role_select))

    def _on_seat(self, ip, seat):
        from meeting_app_panels import VoterPanel
        self._swap(VoterPanel(self, ip, seat, self._show_role_select))


if __name__ == '__main__':
    app = ControlApp()
    app.mainloop()
