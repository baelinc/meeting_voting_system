"""
Meeting Voting System v2.0
Designed by Johnathan Evans

Voter.exe
─────────
Lightweight standalone voter application.
Runs on individual seat computers — no secretary/diagnostic/timer controls.

Features:
  - Auto-discovers Display.exe on startup via UDP broadcast
  - Shows current meeting mode and vote status
  - Three large voting buttons: FOR / AGAINST / ABSTAIN
  - Configurable hotkeys per seat
  - Hotkey LISTEN system (click button, press key to assign)
  - Chair controls (motion/vote/clear) appear automatically for Seat 3

ESP32 USB Mode (backup):
  If a seat unit ESP32 is plugged into this computer via USB, Voter.exe
  can detect it and use its button presses as votes directly over USB
  serial — bypassing ESPNow entirely. Useful when physical buttons
  malfunction but the hardware is still connected.
  The ESP32 still sends ESPNow packets as normal — this is purely additive.
"""

import sys
import os
import json
import threading
import time
import tkinter as tk
from tkinter import ttk

# Add parent to path so we can import core modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core.discovery import AutoDiscovery

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(BASE_DIR, 'voter_config.json')

# ── Config persistence ────────────────────────────────────────────
def load_cfg():
    try:
        with open(CFG_PATH) as f: return json.load(f)
    except: return {}

def save_cfg(d):
    try:
        with open(CFG_PATH, 'w') as f: json.dump(d, f, indent=2)
    except: pass

# ── HTTP helpers ──────────────────────────────────────────────────
import urllib.request, urllib.error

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

# ── Palette ───────────────────────────────────────────────────────
BG      = '#08090d'; PANEL   = '#0f1117'; BORDER  = '#1c2130'
TEXT    = '#f0f2f7'; SUB     = '#6b7589'; ACCENT  = '#d4a843'
FOR     = '#1fbe5a'; AGAINST = '#e63b3b'; ABSTAIN = '#4a5568'
MOTION  = '#f0a000'; VOTE    = '#3a7ef5'; TIMER   = '#22d3ee'

def fmt_time(s):
    s = max(0, int(s))
    return f'{s//60}:{s%60:02d}'


# ══════════════════════════════════════════════════════════════════
#  ESP32 SERIAL LISTENER
#  Reads the seat/chair ESP32 plugged into this computer via USB.
#  When a button is pressed on the hardware, the ESP32 sends a
#  serial line. We intercept it and send an HTTP vote directly,
#  bypassing the ESPNow → master → Display path.
#  This is a backup — ESPNow still works simultaneously.
# ══════════════════════════════════════════════════════════════════
class Esp32UsbVoter:
    """
    Connects to a seat/chair ESP32 over USB serial.
    Detects button presses from its serial output and forwards
    them as HTTP votes to Display.exe's server.
    """

    BAUD        = 115200
    POLL_S      = 2.0   # reconnect delay
    # The ESP32 seat unit prints lines like:  [BTN] Seat 1 → for
    # The keypad version prints:              [KEY] Seat 1 → for

    def __init__(self, server_ip, district, on_press=None, on_status=None):
        self.server_ip = server_ip
        self.district  = str(district)
        self.on_press  = on_press  or (lambda action: None)
        self.on_status = on_status or (lambda msg, ok: None)
        self._running  = False
        self._serial   = None
        self._port     = None
        self._thread   = None

    def start(self):
        self._running = True
        self._thread  = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._serial:
            try: self._serial.close()
            except: pass

    def get_port(self):
        return self._port or ''

    def _run(self):
        while self._running:
            port = self._find_esp32()
            if not port:
                self.on_status('ESP32 not detected on USB', False)
                time.sleep(self.POLL_S)
                continue

            self._port = port
            self.on_status(f'ESP32 connected ({port})', True)

            try:
                while self._running and self._serial.is_open:
                    if self._serial.in_waiting:
                        line = self._serial.readline().decode(errors='ignore').strip()
                        if line:
                            self._parse_line(line)
                    else:
                        time.sleep(0.01)
            except Exception as e:
                print(f"[USB] Lost: {e}")
            finally:
                try: self._serial.close()
                except: pass
                self._serial = None
                self._port   = None
                self.on_status('ESP32 disconnected', False)

            time.sleep(self.POLL_S)

    def _find_esp32(self):
        """
        Scan COM ports for a seat/chair ESP32.
        Identified by its startup message or [BTN]/[KEY] output lines.
        """
        try:
            import serial
            import serial.tools.list_ports
        except ImportError:
            return None

        for p in serial.tools.list_ports.comports():
            try:
                s = serial.Serial(p.device, self.BAUD, timeout=3)
                time.sleep(1.5)   # let CDC settle after open
                deadline = time.time() + 3.0
                while time.time() < deadline:
                    if s.in_waiting:
                        line = s.readline().decode(errors='ignore').strip()
                        # Seat unit identifies itself on boot
                        if ('Seat' in line and 'Voter Unit' in line) or \
                           ('Chair Unit' in line) or \
                           ('[BTN]' in line) or ('[KEY]' in line):
                            self._serial = s
                            print(f"[USB] Found ESP32 on {p.device}: {line}")
                            return p.device
                    time.sleep(0.05)
                s.close()
            except Exception:
                pass
        return None

    def _parse_line(self, line):
        """
        Parse a button press line from the ESP32 serial output.
        Formats:
          [BTN] Seat 1 → for
          [BTN] Chair → motion
          [KEY] Seat 2 → against
          [KEY] Timer → activate
        """
        if '[BTN]' not in line and '[KEY]' not in line:
            return

        line_lower = line.lower()
        action = None
        for a in ('for', 'against', 'abstain', 'motion', 'vote', 'clear',
                  'activate', 'start', 'pause', 'donate', 'end'):
            if f'→ {a}' in line_lower or f'-> {a}' in line_lower:
                action = a
                break

        if not action:
            return

        print(f"[USB] Button detected: {action}")
        self.on_press(action)

        # Route to server
        if action in ('for', 'against', 'abstain'):
            r = http_post(
                f'http://{self.server_ip}:5000/api/button',
                {'district': self.district, 'button': action}
            )
            status = 'OK' if r and 'status' in r else 'FAILED'
            print(f"[USB] Vote sent: {action} → {status}")
        elif action in ('motion', 'vote', 'clear'):
            r = http_post(f'http://{self.server_ip}:5000/api/secretary/{action}')
            print(f"[USB] Chair action: {action} → {'OK' if r else 'FAILED'}")


# ══════════════════════════════════════════════════════════════════
#  VOTER APP
# ══════════════════════════════════════════════════════════════════
class VoterApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.cfg       = load_cfg()
        self.title(f'Meeting Voting System {VERSION} — Voter')
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(400, 500)
        W, H = 460, 580
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f'{W}x{H}+{(sw-W)//2}+{(sh-H)//2}')

        self._server_ip  = self.cfg.get('server_ip', '')
        self._district   = self.cfg.get('district', '')
        self._cur_frame  = None
        self._esp_voter  = None

        self._show_connect()

    def _swap(self, frame):
        if self._cur_frame:
            self._cur_frame.pack_forget()
        self._cur_frame = frame
        frame.pack(fill='both', expand=True)

    # ── Connection / discovery ────────────────────────────────────
    def _show_connect(self):
        frame = tk.Frame(self, bg=BG)
        self._swap(frame)

        tk.Label(frame, text='MEETING VOTING SYSTEM',
                 bg=BG, fg=ACCENT, font=('Helvetica', 18, 'bold')
                 ).pack(pady=(32, 2))
        tk.Label(frame, text=f'Voter  {VERSION}  ·  {AUTHOR}',
                 bg=BG, fg=SUB, font=('Helvetica', 9)).pack(pady=(0, 28))

        self._conn_status = tk.Label(frame, text='Searching for Display.exe…',
                                      bg=BG, fg=SUB, font=('Helvetica', 11))
        self._conn_status.pack(pady=(8, 0))

        # Manual IP fallback
        self._ip_frame = tk.Frame(frame, bg=BG)
        tk.Label(self._ip_frame, text='Display.exe IP:',
                 bg=BG, fg=SUB, font=('Helvetica', 10)).pack(anchor='w', padx=32)
        self._ip_var = tk.StringVar(value=self._server_ip)
        ip_row = tk.Frame(self._ip_frame, bg=BG)
        ip_row.pack(fill='x', padx=32, pady=(4, 0))
        tk.Entry(ip_row, textvariable=self._ip_var,
                 bg='#0a0c10', fg=TEXT, insertbackground=TEXT,
                 relief='flat', font=('Helvetica', 13),
                 highlightthickness=1, highlightbackground=BORDER,
                 highlightcolor=ACCENT).pack(side='left', fill='x', expand=True, ipady=7)
        tk.Button(ip_row, text='Connect',
                  bg=ACCENT, fg='#000', relief='flat', cursor='hand2',
                  font=('Helvetica', 11, 'bold'), padx=12,
                  command=self._manual_connect
                  ).pack(side='right', padx=(8, 0), ipady=7)

        tk.Button(frame, text='🔍  Search Again',
                  bg=PANEL, fg=TIMER, relief='flat', cursor='hand2',
                  font=('Helvetica', 10, 'bold'),
                  highlightthickness=1, highlightbackground=TIMER,
                  command=self._start_discover
                  ).pack(pady=(16, 0), padx=32, fill='x')

        self.after(300, self._start_discover)

    def _start_discover(self):
        self._conn_status.config(text='Searching for Display.exe…', fg=SUB)
        AutoDiscovery(
            on_found  = self._on_found,
            on_failed = self._on_failed,
            saved_ip  = self._server_ip,
        ).start(status_callback=lambda m: self.after(
            0, lambda: self._conn_status.config(text=m, fg=SUB)))

    def _on_found(self, ip):
        self._server_ip = ip
        self.cfg['server_ip'] = ip
        save_cfg(self.cfg)
        self.after(0, self._show_seat_select)

    def _on_failed(self):
        self.after(0, lambda: [
            self._conn_status.config(
                text='Not found — enter IP or click Search Again', fg=AGAINST),
            self._ip_frame.pack(fill='x', pady=(16, 0))
        ])

    def _manual_connect(self):
        ip = self._ip_var.get().strip()
        if ip: self._on_found(ip)

    # ── Seat select ───────────────────────────────────────────────
    def _show_seat_select(self):
        ip = self._server_ip
        frame = tk.Frame(self, bg=BG)
        self._swap(frame)

        tk.Label(frame, text='SELECT YOUR SEAT',
                 bg=BG, fg=VOTE, font=('Helvetica', 16, 'bold')
                 ).pack(pady=(28, 6))
        tk.Label(frame, text='Tap the seat you are sitting in.',
                 bg=BG, fg=SUB, font=('Helvetica', 10)).pack(pady=(0, 20))

        tiles = tk.Frame(frame, bg=BG)
        tiles.pack(fill='both', expand=True, padx=24)
        tiles.columnconfigure(0, weight=1)

        # Fetch seat/president info
        state_data = http_get(f'http://{ip}:5000/api/state')
        president  = str((state_data or {}).get('president_district', '3'))

        for seat in range(1, 6):
            d          = str(seat)
            is_chair   = (d == president)
            color      = ACCENT if is_chair else VOTE
            bg_tile    = '#1a1200' if is_chair else PANEL
            badge      = '  ★ CHAIR' if is_chair else ''

            tile = tk.Frame(tiles, bg=bg_tile, cursor='hand2',
                            highlightthickness=2, highlightbackground=color)
            tile.grid(row=seat-1, column=0, sticky='ew', pady=(0, 6), ipady=6)

            row_f = tk.Frame(tile, bg=bg_tile); row_f.pack(fill='x', padx=16, pady=6)
            tk.Label(row_f, text=f'Seat {d}', bg=bg_tile, fg=SUB,
                     font=('Helvetica', 9)).pack(side='left')
            if badge:
                tk.Label(row_f, text=badge, bg=bg_tile, fg=ACCENT,
                         font=('Helvetica', 9, 'bold')).pack(side='right')
            tk.Label(tile, text=f'SEAT {d}', bg=bg_tile, fg=color,
                     font=('Helvetica', 14, 'bold')).pack(anchor='w', padx=16, pady=(0, 6))

            def on_click(e, dist=d):
                self.cfg['district'] = dist
                save_cfg(self.cfg)
                self._district = dist
                self._show_voter(dist)

            for w in [tile] + tile.winfo_children() + row_f.winfo_children():
                try: w.bind('<Button-1>', on_click)
                except: pass

    # ── Voter panel ───────────────────────────────────────────────
    def _show_voter(self, district):
        ip = self._server_ip

        # Stop any existing ESP32 USB voter
        if self._esp_voter:
            self._esp_voter.stop()
            self._esp_voter = None

        frame = VoterFrame(
            self, ip, district,
            on_back        = self._show_seat_select,
            on_esp_status  = lambda msg, ok: None,   # updated below
        )
        self._swap(frame)

        # Start ESP32 USB backup voter
        self._esp_voter = Esp32UsbVoter(
            server_ip = ip,
            district  = district,
            on_press  = lambda action: self.after(0, lambda: frame.on_usb_press(action)),
            on_status = lambda msg, ok: self.after(0, lambda: frame.set_usb_status(msg, ok)),
        )
        self._esp_voter.start()

    def on_destroy(self):
        if self._esp_voter:
            self._esp_voter.stop()


# ══════════════════════════════════════════════════════════════════
#  VOTER FRAME  (the actual voting UI)
# ══════════════════════════════════════════════════════════════════
class VoterFrame(tk.Frame):

    def __init__(self, master, server_ip, district, on_back, on_esp_status=None):
        super().__init__(master, bg=BG)
        self.server_ip    = server_ip
        self.district     = str(district)
        self.on_back      = on_back
        self.my_vote      = None
        self.mode         = 'idle'
        self.is_president = False
        self._default_sec = 180
        self._hotkey_binding_ids = []

        # Load saved hotkeys for this seat
        hk = self.cfg.get(f'hotkeys_{self.district}',
                           {'for': 'F1', 'against': 'F2', 'abstain': 'F3'})
        self.hk_for     = hk['for']
        self.hk_against = hk['against']
        self.hk_abstain = hk['abstain']

        self._build()
        self._bind_hotkeys()
        self._fetch_state()
        self._start_poll()

    @property
    def cfg(self):
        return load_cfg()

    # ── Build UI ──────────────────────────────────────────────────
    def _build(self):
        # Header
        hdr = tk.Frame(self, bg=BG); hdr.pack(fill='x', padx=16, pady=(14, 0))
        tk.Button(hdr, text='← Seat Select', bg=BG, fg=SUB, bd=0,
                  cursor='hand2', font=('Helvetica', 10),
                  activebackground=BG, activeforeground=TEXT,
                  command=self.on_back).pack(side='left')
        tk.Label(hdr, text=f'SEAT {self.district}', bg=BG, fg=ACCENT,
                 font=('Helvetica', 18, 'bold')).pack(side='left', padx=12)

        # Scrollable inner
        canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        sb     = tk.Scrollbar(self, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        self._inner = tk.Frame(canvas, bg=BG)
        wid = canvas.create_window((0, 0), window=self._inner, anchor='nw')
        self._inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfig(wid, width=e.width))

        p = self._inner

        # Mode strip
        sf = tk.Frame(p, bg=PANEL); sf.pack(fill='x', padx=16, pady=(10, 0))
        self.mode_lbl = tk.Label(sf, text='STANDBY', bg=PANEL, fg=SUB,
                                  font=('Helvetica', 13, 'bold'), padx=12, pady=6)
        self.mode_lbl.pack(side='left')
        self.conn_lbl = tk.Label(sf, text='● Connecting…', bg=PANEL,
                                  fg=AGAINST, font=('Helvetica', 9), padx=12)
        self.conn_lbl.pack(side='right')

        # Vote status
        self.vote_status = tk.Label(p, text='Waiting for vote to begin.',
                                     bg=BG, fg=SUB, font=('Helvetica', 11))
        self.vote_status.pack(pady=(14, 0))

        # Vote buttons — large and easy to tap
        bf = tk.Frame(p, bg=BG); bf.pack(fill='x', padx=16, pady=(14, 0))
        for col in range(3): bf.columnconfigure(col, weight=1)

        self.btn_for     = self._vbtn(bf, '✓\nFOR',     FOR,     0, lambda: self._vote('for'))
        self.btn_against = self._vbtn(bf, '✗\nAGAINST', AGAINST, 1, lambda: self._vote('against'))
        self.btn_abstain = self._vbtn(bf, '—\nABSTAIN', ABSTAIN, 2, lambda: self._vote('abstain'))

        # Hotkey hints
        hf = tk.Frame(p, bg=BG); hf.pack(fill='x', padx=16)
        for col in range(3): hf.columnconfigure(col, weight=1)
        self.hk_lf  = tk.Label(hf, text=self.hk_for,     bg=BG, fg='#2a3555', font=('Helvetica', 9), anchor='center')
        self.hk_la  = tk.Label(hf, text=self.hk_against,  bg=BG, fg='#2a3555', font=('Helvetica', 9), anchor='center')
        self.hk_lab = tk.Label(hf, text=self.hk_abstain,  bg=BG, fg='#2a3555', font=('Helvetica', 9), anchor='center')
        self.hk_lf.grid(row=0, column=0, sticky='ew')
        self.hk_la.grid(row=0, column=1, sticky='ew', padx=8)
        self.hk_lab.grid(row=0, column=2, sticky='ew')

        tk.Button(p, text='⌨  Change Hotkeys', bg=PANEL, fg=SUB, relief='flat',
                  cursor='hand2', font=('Helvetica', 9),
                  command=self._edit_hotkeys).pack(pady=(8, 0))

        self.info_lbl = tk.Label(p, text='', bg=BG, fg=SUB,
                                  font=('Helvetica', 11), wraplength=380, justify='center')
        self.info_lbl.pack(pady=(10, 0))

        # ── ESP32 USB status strip ─────────────────────────────────
        self._usb_frame = tk.Frame(p, bg=PANEL)
        self._usb_frame.pack(fill='x', padx=16, pady=(16, 0))
        tk.Label(self._usb_frame, text='ESP32 USB',
                 bg=PANEL, fg=SUB, font=('Helvetica', 8),
                 padx=10, pady=4).pack(side='left')
        self._usb_lbl = tk.Label(self._usb_frame,
                                   text='● Scanning for ESP32…',
                                   bg=PANEL, fg=SUB, font=('Helvetica', 8))
        self._usb_lbl.pack(side='left')
        tk.Label(self._usb_frame,
                 text='Buttons on the plugged-in ESP32 also cast votes',
                 bg=PANEL, fg='#1c2130', font=('Helvetica', 7)
                 ).pack(side='right', padx=8)

        # ── Chair-only controls (hidden until confirmed) ────────────
        self._chair_sep = tk.Label(p, text='─── CHAIR CONTROLS ───',
                                    bg=BG, fg='#1c2130', font=('Helvetica', 9))
        self._chair_btns = tk.Frame(p, bg=BG)
        cf = self._chair_btns
        for col in range(3): cf.columnconfigure(col, weight=1)
        def _cbtn(text, bg, fg, col, cmd):
            tk.Button(cf, text=text, bg=bg, fg=fg, relief='flat',
                      cursor='hand2', font=('Helvetica', 11, 'bold'),
                      padx=8, pady=10, command=cmd
                      ).grid(row=0, column=col, sticky='nsew',
                             padx=(0 if col==0 else 6, 0))
        _cbtn('⚑ MOTION', '#1e1500', MOTION, 0, lambda: self._chair_cmd('motion'))
        _cbtn('✓ VOTE',   '#050f28', VOTE,   1, lambda: self._chair_cmd('vote'))
        _cbtn('✕ CLEAR',  '#200010', AGAINST,2, lambda: self._chair_cmd('clear'))
        self._chair_result = tk.Label(p, text='', bg=BG, fg=SUB, font=('Helvetica', 9))
        self._chair_sep.pack_forget()
        self._chair_btns.pack_forget()
        self._chair_result.pack_forget()

    def _vbtn(self, parent, text, color, col, cmd):
        btn = tk.Button(parent, text=text, bg=PANEL, fg=TEXT,
                        font=('Helvetica', 16, 'bold'), relief='flat',
                        cursor='hand2', height=4, command=cmd,
                        activebackground=color, activeforeground='#fff',
                        highlightthickness=2, highlightbackground=BORDER)
        btn.grid(row=0, column=col, sticky='nsew', padx=(0 if col==0 else 6, 0))
        btn._color = color
        return btn

    # ── Voting ────────────────────────────────────────────────────
    def _vote(self, action):
        if self.mode not in ('vote', 'motion'):
            self.info_lbl.config(text='No vote in progress.', fg=SUB)
            return
        r = http_post(f'http://{self.server_ip}:5000/api/button',
                      {'district': self.district, 'button': action})
        if r:
            self.my_vote = action
            self._refresh_btns()

    def on_usb_press(self, action):
        """Called when ESP32 USB button press is detected."""
        if action in ('for', 'against', 'abstain'):
            self._vote(action)
            # Flash a brief indicator
            self._usb_lbl.config(
                text=f'● Button: {action.upper()}',
                fg=FOR if action=='for' else AGAINST if action=='against' else SUB)
            self.after(1500, lambda: self.set_usb_status(
                f'Connected ({self._get_usb_port()})', True))
        elif action in ('motion', 'vote', 'clear'):
            if self.is_president:
                self._chair_cmd(action)

    def _get_usb_port(self):
        try:
            app = self.winfo_toplevel()
            if app._esp_voter:
                return app._esp_voter.get_port()
        except: pass
        return ''

    def set_usb_status(self, msg, ok):
        try:
            self._usb_lbl.config(
                text=f'{"●" if ok else "○"} {msg}',
                fg=FOR if ok else SUB)
        except: pass

    def _chair_cmd(self, action):
        r = http_post(f'http://{self.server_ip}:5000/api/secretary/{action}')
        if r and 'error' in r:
            self._chair_result.config(text=r['error'], fg=AGAINST)
        else:
            self._chair_result.config(text='', fg=SUB)

    def _refresh_btns(self):
        colors = {'for': FOR, 'against': AGAINST, 'abstain': ABSTAIN}
        labels = {'for': 'You voted: FOR  ✓', 'against': 'You voted: AGAINST  ✗',
                  'abstain': 'You voted: ABSTAIN  —'}
        v = self.my_vote
        for btn, key in [(self.btn_for,'for'),(self.btn_against,'against'),(self.btn_abstain,'abstain')]:
            if v == key:
                btn.config(bg=colors[key], fg='#fff',
                           highlightbackground=colors[key], highlightthickness=3)
            else:
                btn.config(bg=PANEL, fg=TEXT,
                           highlightbackground=BORDER, highlightthickness=2)
        self.vote_status.config(
            text=labels.get(v,'') if v else 'You have not voted yet.',
            fg=colors.get(v, SUB) if v else SUB)

    # ── Hotkeys ───────────────────────────────────────────────────
    def _bind_hotkeys(self):
        root = self.winfo_toplevel()
        for bid in self._hotkey_binding_ids:
            try: root.unbind(bid[0], bid[1])
            except: pass
        self._hotkey_binding_ids = []
        for key, action in [(self.hk_for,'for'),(self.hk_against,'against'),(self.hk_abstain,'abstain')]:
            if not key: continue
            seq = f'<{key}>'
            try:
                bid = root.bind(seq, lambda e, a=action: self._vote(a), add=False)
                self._hotkey_binding_ids.append((seq, bid))
            except: pass

    def _edit_hotkeys(self):
        win = tk.Toplevel(self); win.title('Hotkeys'); win.configure(bg=BG)
        win.geometry('400x280'); win.resizable(False, False); win.grab_set()
        tk.Label(win, text='HOTKEY SETTINGS', bg=BG, fg=ACCENT,
                 font=('Helvetica', 13, 'bold')).pack(padx=20, pady=(16, 4), anchor='w')
        tk.Label(win, text='Click LISTEN then press any key to assign it.',
                 bg=BG, fg=SUB, font=('Helvetica', 9)).pack(padx=20, pady=(0,12), anchor='w')

        pending = {'for': self.hk_for, 'against': self.hk_against, 'abstain': self.hk_abstain}
        listen_btn_refs = {}

        def make_row(action, label, current_key):
            row = tk.Frame(win, bg=BG); row.pack(fill='x', padx=20, pady=5)
            tk.Label(row, text=label, bg=BG, fg=SUB,
                     font=('Helvetica', 10), width=12, anchor='w').pack(side='left')
            key_lbl = tk.Label(row, text=current_key, bg=PANEL, fg=TEXT,
                                font=('Helvetica', 10, 'bold'), width=10,
                                relief='flat', padx=6, pady=4,
                                highlightthickness=1, highlightbackground=BORDER)
            key_lbl.pack(side='left', padx=8)
            listen_btn = tk.Button(row, text='LISTEN', bg=PANEL, fg=TIMER,
                                    font=('Helvetica', 9, 'bold'), relief='flat',
                                    cursor='hand2', padx=10, pady=4,
                                    highlightthickness=1, highlightbackground=TIMER)
            listen_btn.pack(side='left')
            listen_btn_refs[action] = (listen_btn, key_lbl)

            def start_listen(act=action, btn=listen_btn, lbl=key_lbl):
                for a, (b, _) in listen_btn_refs.items():
                    if a != act: b.config(text='LISTEN', bg=PANEL, fg=TIMER)
                btn.config(text='● LISTENING…', bg=TIMER, fg='#000')
                try: win.unbind('<KeyPress>')
                except: pass
                def on_key(event, act=act, btn=btn, lbl=lbl):
                    key = event.keysym
                    if key in ('Shift_L','Shift_R','Control_L','Control_R',
                               'Alt_L','Alt_R','Super_L','Super_R','Caps_Lock'):
                        return
                    pending[act] = key
                    lbl.config(text=key, fg=FOR)
                    btn.config(text='✓ CAPTURED', bg='#0a1f0a', fg=FOR,
                               highlightbackground=FOR)
                    try: win.unbind('<KeyPress>')
                    except: pass
                win.bind('<KeyPress>', on_key)
                win.focus_set()
            listen_btn.config(command=start_listen)

        make_row('for',     'FOR key',     self.hk_for)
        make_row('against', 'AGAINST key', self.hk_against)
        make_row('abstain', 'ABSTAIN key', self.hk_abstain)

        def save():
            self.hk_for     = pending['for']
            self.hk_against = pending['against']
            self.hk_abstain = pending['abstain']
            cfg = load_cfg()
            cfg[f'hotkeys_{self.district}'] = {
                'for': self.hk_for, 'against': self.hk_against, 'abstain': self.hk_abstain}
            save_cfg(cfg)
            self.hk_lf.config(text=self.hk_for)
            self.hk_la.config(text=self.hk_against)
            self.hk_lab.config(text=self.hk_abstain)
            self._bind_hotkeys()
            win.destroy()

        tk.Button(win, text='Save & Close', bg=ACCENT, fg='#000',
                  font=('Helvetica', 11, 'bold'), relief='flat', cursor='hand2',
                  command=save).pack(padx=20, fill='x', ipady=8, pady=(12, 0))

    # ── Polling ───────────────────────────────────────────────────
    def _fetch_state(self):
        def do():
            data = http_get(f'http://{self.server_ip}:5000/api/state')
            if data: self.after(0, self._apply, data)
        threading.Thread(target=do, daemon=True).start()

    def _start_poll(self):
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def _poll_loop(self):
        while True:
            data = http_get(f'http://{self.server_ip}:5000/api/state')
            self.after(0, self._apply, data)
            time.sleep(1.5)

    def _apply(self, data):
        if data is None:
            self.conn_lbl.config(text='● Disconnected', fg=AGAINST)
            return
        self.conn_lbl.config(text='● Connected', fg=FOR)

        new_mode = data.get('mode', 'idle')
        votes    = data.get('votes', {})
        motion   = data.get('motion', {})
        timer    = data.get('timer', {})

        # Check president/chair
        pd       = str(data.get('president_district', '') or '')
        is_pres  = (pd == self.district)
        if is_pres and not self.is_president:
            self.is_president = True
            self._chair_sep.config(fg=ACCENT)
            self._chair_sep.pack(pady=(16, 4))
            self._chair_btns.pack(fill='x', padx=16, pady=(0, 4))
            self._chair_result.pack(padx=16, anchor='w')
        elif not is_pres and self.is_president:
            self.is_president = False
            self._chair_sep.pack_forget()
            self._chair_btns.pack_forget()
            self._chair_result.pack_forget()

        if new_mode == 'idle' and self.mode != 'idle':
            self.my_vote = None; self._refresh_btns()
        if new_mode == 'vote':
            sv = votes.get(self.district)
            if sv is None and self.my_vote is not None:
                self.my_vote = None; self._refresh_btns()
        self.mode = new_mode

        mlabels = {'idle':'STANDBY','motion':'MOTION MODE',
                   'vote':'VOTE IN PROGRESS','timer':'PUBLIC COMMENT'}
        mcolors = {'idle':SUB,'motion':MOTION,'vote':VOTE,'timer':TIMER}
        self.mode_lbl.config(text=mlabels.get(new_mode, new_mode.upper()),
                              fg=mcolors.get(new_mode, SUB))

        if new_mode == 'motion':
            parts = []
            if motion.get('mover'):    parts.append(f"Motion: Seat {motion['mover']['district']}")
            if motion.get('seconder'): parts.append(f"Second: Seat {motion['seconder']['district']}")
            self.info_lbl.config(
                text=' | '.join(parts) if parts else 'Press FOR to make or second the motion.',
                fg=MOTION)
        elif new_mode == 'vote':
            cast = sum(1 for v in votes.values() if v)
            self.info_lbl.config(text=f'{cast} of 5 votes cast.', fg=VOTE)
        elif new_mode == 'timer':
            rem = timer.get('remaining_seconds', 0)
            self.info_lbl.config(text=f'Public comment timer: {fmt_time(rem)}', fg=TIMER)
        else:
            self.info_lbl.config(text='Waiting for secretary to start motion or vote.', fg=SUB)


# ── Entry point ───────────────────────────────────────────────────
if __name__ == '__main__':
    app = VoterApp()
    app.mainloop()
