"""
Meeting Voting System v2.0
Designed by Johnathan Evans

meeting_app_panels.py
─────────────────────
Shared UI panel classes used by Control.exe.
Extracted from v1 meeting_app.py — all panels work identically,
they just connect to Display.exe's server instead of a Raspberry Pi.
"""
"""
Meeting Voting System — Unified Windows Application  v1.0
Designed by Johnathan Evans

Single executable: choose your role on launch, all settings remembered.

Roles:
  Display       → launches browser display (top-of-screen strip)
  Secretary     → full motion/vote/timer/clear control panel
  Timer Keeper  → public comment timer controls
  Voter         → choose seat → vote

Chair's voter app (Seat 3) also includes timer controls.

Build:
  python -m pip install pyinstaller
  python -m PyInstaller --onefile --noconsole --name MeetingSystem meeting_app.py
"""

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

import tkinter as tk
from tkinter import ttk, messagebox
import threading, json, os, sys, time, subprocess, urllib.request, urllib.error

# ─────────────────────────────────────────────────────────────────────────────
#  Persistence
# ─────────────────────────────────────────────────────────────────────────────
def cfg_path():
    base = os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else __file__)
    return os.path.join(base, 'meeting_config.json')

def load_cfg():
    try:
        with open(cfg_path()) as f: return json.load(f)
    except: return {}

def save_cfg(d):
    try:
        with open(cfg_path(), 'w') as f: json.dump(d, f, indent=2)
    except: pass

# ─────────────────────────────────────────────────────────────────────────────
#  HTTP helpers
# ─────────────────────────────────────────────────────────────────────────────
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

def fmt_time(s):
    s = max(0, int(s))
    return f'{s // 60}:{s % 60:02d}'

# ─────────────────────────────────────────────────────────────────────────────
#  UDP Auto-Discovery
#  Sends a broadcast on port 5001; the server replies with its IP.
#  Falls back gracefully if network is unreachable.
# ─────────────────────────────────────────────────────────────────────────────
DISCOVERY_PORT  = 5001
DISCOVERY_MAGIC = b"MEETING_DISCOVER"
DISCOVERY_PREFIX = "MEETING_SERVER:"

def discover_server(timeout=2.0, retries=3):
    """
    Broadcast on the LAN and return the first server IP found, or None.
    Tries on all available network interfaces by sending to 255.255.255.255
    as well as subnet-specific broadcasts.
    """
    import socket

    found_ip = None

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(timeout / retries)

    try:
        sock.bind(("", 0))
        for attempt in range(retries):
            # Send to global broadcast AND common hotspot subnet
            for bcast in ("255.255.255.255", "10.42.0.255", "192.168.1.255",
                          "192.168.0.255", "192.168.50.255"):
                try:
                    sock.sendto(DISCOVERY_MAGIC, (bcast, DISCOVERY_PORT))
                except Exception:
                    pass
            try:
                data, addr = sock.recvfrom(256)
                msg = data.decode(errors="ignore").strip()
                if msg.startswith(DISCOVERY_PREFIX):
                    # Format: MEETING_SERVER:<ip>:<port>
                    parts = msg[len(DISCOVERY_PREFIX):].split(":")
                    found_ip = parts[0]
                    break
            except socket.timeout:
                continue
    except Exception:
        pass
    finally:
        sock.close()

    return found_ip

def find_browser():
    candidates = [
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
        os.path.expandvars(r'%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe'),
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
        os.path.expandvars(r'%PROGRAMFILES(x86)%\Microsoft\Edge\Application\msedge.exe'),
    ]
    for p in candidates:
        if os.path.exists(p): return p
    return None

# ─────────────────────────────────────────────────────────────────────────────
#  Colours
# ─────────────────────────────────────────────────────────────────────────────
DARK   = '#08090d'; PANEL  = '#0f1117'; BORDER = '#1c2130'
TEXT   = '#f0f2f7'; SUB    = '#6b7589'; ACCENT = '#d4a843'
FOR    = '#1fbe5a'; AGAINST = '#e63b3b'; ABSTAIN = '#4a5568'
MOTION = '#f0a000'; VOTE   = '#3a7ef5'; TIMER  = '#22d3ee'

# ─────────────────────────────────────────────────────────────────────────────
#  Shared widgets / helpers
# ─────────────────────────────────────────────────────────────────────────────
def make_entry(parent, var, color=ACCENT, width=None):
    kw = dict(textvariable=var, bg='#0a0c10', fg=TEXT, insertbackground=TEXT,
              relief='flat', font=('Helvetica', 12),
              highlightthickness=1, highlightbackground=BORDER,
              highlightcolor=color)
    if width: kw['width'] = width
    return tk.Entry(parent, **kw)

def section_label(parent, text, color=SUB):
    tk.Label(parent, text=text, bg=DARK, fg=color,
             font=('Helvetica', 9), anchor='w').pack(fill='x', padx=20, pady=(12, 2))

def big_action_btn(parent, text, bg, fg, cmd, sub=None):
    f = tk.Frame(parent, bg=bg, cursor='hand2')
    f.pack(fill='x', padx=20, pady=(0, 8))
    tk.Label(f, text=text, bg=bg, fg=fg,
             font=('Helvetica', 13, 'bold'), anchor='center').pack(pady=(10, 2 if sub else 10))
    if sub:
        tk.Label(f, text=sub, bg=bg, fg=fg,
                 font=('Helvetica', 9), anchor='center').pack(pady=(0, 8))
    for w in [f] + f.winfo_children():
        w.bind('<Button-1>', lambda e: cmd())
    return f

# ═════════════════════════════════════════════════════════════════════════════
#  ROLE SELECT SCREEN
# ═════════════════════════════════════════════════════════════════════════════
class RoleSelectFrame(tk.Frame):
    """
    First screen. Shows 4 role tiles. Remembers last role and server IP.
    If a role was previously chosen it is pre-highlighted.
    """
    ROLES = [
        ('secretary',  'SECRETARY',     '📋',  MOTION,  'Full motion, vote & timer control'),
        ('timer',      'TIMER KEEPER',  '⏱',  TIMER,   'Control public comment timer'),
        ('voter',      'VOTER',         '🗳',  VOTE,    'Cast your vote as a member'),
        ('diagnostic', 'DIAGNOSTIC',    '🔧',  '#22d3ee','Check devices, buttons & system health'),
    ]

    def __init__(self, master, on_select):
        super().__init__(master, bg=DARK)
        self.on_select = on_select
        self._build()

    def _build(self):
        # Title
        tk.Label(self, text='MEETING VOTING SYSTEM', bg=DARK, fg=ACCENT,
                 font=('Helvetica', 18, 'bold')).pack(pady=(28, 4))
        tk.Label(self, text=f'{VERSION}  —  Designed by {AUTHOR}', bg=DARK, fg=SUB,
                 font=('Helvetica', 9)).pack(pady=(0, 2))
        tk.Label(self, text='Select your role to continue', bg=DARK, fg=SUB,
                 font=('Helvetica', 10)).pack(pady=(0, 18))

        # Role grid — 2 columns, last tile spans full width if count is odd
        grid = tk.Frame(self, bg=DARK)
        grid.pack(padx=24, fill='both', expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        for i, (role, label, icon, color, desc) in enumerate(self.ROLES):
            row, col = divmod(i, 2)
            # If last item and odd count, span both columns
            colspan = 2 if (i == len(self.ROLES) - 1 and len(self.ROLES) % 2 == 1) else 1
            tile = tk.Frame(grid, bg=PANEL, cursor='hand2',
                            highlightthickness=2, highlightbackground=BORDER)
            tile.grid(row=row, column=col, columnspan=colspan,
                      padx=(0, 8 if col == 0 and colspan == 1 else 0),
                      pady=(0, 8), sticky='nsew', ipadx=8, ipady=12)
            grid.rowconfigure(row, weight=1)

            tk.Label(tile, text=icon, bg=PANEL, fg=color,
                     font=('Helvetica', 28)).pack(pady=(16, 4))
            tk.Label(tile, text=label, bg=PANEL, fg=color,
                     font=('Helvetica', 14, 'bold')).pack()
            tk.Label(tile, text=desc, bg=PANEL, fg=SUB,
                     font=('Helvetica', 9), wraplength=160).pack(pady=(4, 16))

            def on_enter(e, t=tile, c=color):
                t.config(highlightbackground=c)
            def on_leave(e, t=tile):
                t.config(highlightbackground=BORDER)
            def on_click(e, r=role):
                self.on_select(r)

            for w in [tile] + tile.winfo_children():
                w.bind('<Enter>', on_enter)
                w.bind('<Leave>', on_leave)
                w.bind('<Button-1>', on_click)

        # Server IP row with auto-detect
        ip_frame = tk.Frame(self, bg=DARK)
        ip_frame.pack(fill='x', padx=24, pady=(14, 4))

        tk.Label(ip_frame, text='SERVER IP:', bg=DARK, fg=SUB,
                 font=('Helvetica', 9)).pack(side='left')
        self.ip_var = tk.StringVar()
        make_entry(ip_frame, self.ip_var).pack(side='left', padx=8, ipady=5, fill='x', expand=True)

        self._detect_btn = tk.Button(
            ip_frame, text='🔍 Auto-Detect', bg=PANEL, fg=TIMER,
            relief='flat', cursor='hand2', font=('Helvetica', 9, 'bold'),
            highlightthickness=1, highlightbackground=TIMER,
            activebackground=TIMER, activeforeground='#000',
            padx=8, command=self._start_detect)
        self._detect_btn.pack(side='right')

        # Status line below IP row
        self._detect_status = tk.Label(self, text='', bg=DARK, fg=SUB, font=('Helvetica', 9))
        self._detect_status.pack(pady=(0, 12))

    def _start_detect(self):
        """Kick off discovery in a background thread, animate the button."""
        self._detect_btn.config(text='Searching…', state='disabled', fg=SUB)
        self._detect_status.config(text='Broadcasting on local network…', fg=SUB)
        self._anim_step = 0
        self._animate()
        threading.Thread(target=self._do_detect, daemon=True).start()

    _ANIM = ['Searching .  ', 'Searching .. ', 'Searching ...']

    def _animate(self):
        if self._detect_btn.cget('state') == 'disabled':
            self._detect_btn.config(text=self._ANIM[self._anim_step % 3])
            self._anim_step += 1
            self.after(400, self._animate)

    def _do_detect(self):
        ip = discover_server(timeout=3.0, retries=4)
        self.after(0, self._on_detect_result, ip)

    def _on_detect_result(self, ip):
        self._detect_btn.config(state='normal')
        if ip:
            self.ip_var.set(ip)
            self._detect_btn.config(text='✓ Found', fg=FOR,
                                     highlightbackground=FOR)
            self._detect_status.config(
                text=f'Server found at {ip}  —  select your role to connect', fg=FOR)
            # Reset button label after 3 s
            self.after(3000, lambda: self._detect_btn.config(
                text='🔍 Auto-Detect', fg=TIMER, highlightbackground=TIMER))
        else:
            self._detect_btn.config(text='🔍 Auto-Detect', fg=AGAINST,
                                     highlightbackground=AGAINST)
            self._detect_status.config(
                text='No server found — enter IP manually or check connection', fg=AGAINST)
            self.after(3000, lambda: self._detect_btn.config(
                text='🔍 Auto-Detect', fg=TIMER, highlightbackground=TIMER))

    def get_ip(self):
        return self.ip_var.get().strip()

    def set_ip(self, ip):
        self.ip_var.set(ip)


# ═════════════════════════════════════════════════════════════════════════════
#  DISTRICT SELECT SCREEN  (voter only)
# ═════════════════════════════════════════════════════════════════════════════
class SeatSelectFrame(tk.Frame):
    def __init__(self, master, server_ip, on_select, on_back,
                 show_settings_btn=False, on_settings=None):
        super().__init__(master, bg=DARK)
        self.server_ip       = server_ip
        self.on_select       = on_select
        self.on_back         = on_back
        self._show_settings  = show_settings_btn
        self._on_settings    = on_settings
        self._members        = {}
        self._build()
        self._fetch_members()

    def _build(self):
        hdr = tk.Frame(self, bg=DARK)
        hdr.pack(fill='x', padx=20, pady=(20, 0))
        # Left: back or settings depending on mode
        if self._show_settings:
            # In voter-home mode, ← Back is replaced by ⚙ Settings
            tk.Button(hdr, text='⚙  Settings', bg=PANEL, fg=ACCENT, bd=0,
                      cursor='hand2', font=('Helvetica', 10, 'bold'),
                      relief='flat', padx=8, pady=4,
                      highlightthickness=1, highlightbackground=ACCENT,
                      activebackground=DARK, activeforeground=ACCENT,
                      command=self._on_settings).pack(side='right')
        else:
            tk.Button(hdr, text='← Back', bg=DARK, fg=SUB, bd=0, cursor='hand2',
                      font=('Helvetica', 10), activebackground=DARK, activeforeground=TEXT,
                      command=self.on_back).pack(side='left')
        tk.Label(hdr, text='SELECT YOUR SEAT', bg=DARK, fg=VOTE,
                 font=('Helvetica', 15, 'bold')).pack(side='left', padx=12)

        tk.Label(self, text='Select the seat you are sitting in.',
                 bg=DARK, fg=SUB, font=('Helvetica', 10)).pack(padx=20, pady=(8, 20))

        self.tiles_frame = tk.Frame(self, bg=DARK)
        self.tiles_frame.pack(fill='both', expand=True, padx=20)

        self.status_lbl = tk.Label(self, text='Loading member names…', bg=DARK, fg=SUB,
                                    font=('Helvetica', 10))
        self.status_lbl.pack(pady=10)

    def _start_detect_for_voter(self):
        """Auto-discover server IP when opening directly to voter screen."""
        from core.discovery import AutoDiscovery
        self._voter_status('Searching for Display.exe…', SUB)
        def on_found(ip):
            self.server_ip = ip
            _cfg['server_ip'] = ip
            save_cfg(_cfg)
            # Rebuild on_select with the found IP
            self.on_select = lambda d: self.winfo_toplevel()._on_district(ip, d)
            self.after(0, lambda: [
                self._voter_status(f'Connected: {ip}', FOR),
                self._fetch_members(),
            ])
        def on_failed():
            self.after(0, lambda: self._voter_status(
                'Server not found — open Settings to connect', AGAINST))
        AutoDiscovery(on_found=on_found, on_failed=on_failed,
                      saved_ip=_cfg.get('server_ip','')).start(
            status_callback=lambda m: self.after(0, lambda: self._voter_status(m, SUB))
        )

    def _voter_status(self, msg, color):
        try: self.status_lbl.config(text=msg, fg=color)
        except: pass

    def _fetch_members(self):
        def do():
            data = http_get(f'http://{self.server_ip}:5000/api/state')
            self.after(0, self._populate, data)
        threading.Thread(target=do, daemon=True).start()

    def _populate(self, data):
        if data is None:
            self.status_lbl.config(text='⚠  Cannot reach server — check IP and connection',
                                    fg=AGAINST)
            # Still allow picking by number
            data = {'members': [{'district': str(d), 'name': f'Seat {d}'} for d in range(1, 6)],
                    'president_district': '3'}

        members = data.get('members', [])
        president_d = str(data.get('president_district', '') or '')
        self._members = {str(m['district']): str(m['district']) for m in members}  # seat number only

        for w in self.tiles_frame.winfo_children(): w.destroy()
        self.tiles_frame.columnconfigure(0, weight=1)

        for i, m in enumerate(sorted(members, key=lambda x: int(x['district']))):
            d    = str(m['district'])
            is_president = (d == president_d)

            color = ACCENT if is_president else VOTE
            bg    = '#1a1200' if is_president else PANEL
            badge = '  ★ CHAIR' if is_president else ''

            tile = tk.Frame(self.tiles_frame, bg=bg, cursor='hand2',
                            highlightthickness=2, highlightbackground=color)
            tile.grid(row=i, column=0, sticky='ew', pady=(0, 6), ipady=6)

            row_f = tk.Frame(tile, bg=bg)
            row_f.pack(fill='x', padx=16, pady=6)
            tk.Label(row_f, text=f'Seat {d}', bg=bg, fg=SUB,
                     font=('Helvetica', 9)).pack(side='left')
            if badge:
                tk.Label(row_f, text=badge, bg=bg, fg=ACCENT,
                         font=('Helvetica', 9, 'bold')).pack(side='right')
            tk.Label(tile, text=f'SEAT {d}', bg=bg, fg=color,
                     font=('Helvetica', 14, 'bold')).pack(anchor='w', padx=16, pady=(0, 6))

            def on_click(e, district=d): self.on_select(district)
            def on_enter(e, t=tile, c=color): t.config(highlightbackground=c, highlightthickness=3)
            def on_leave(e, t=tile, c=color): t.config(highlightbackground=c, highlightthickness=2)

            for w in [tile] + list(tile.winfo_children()):
                try:
                    for ww in w.winfo_children():
                        ww.bind('<Button-1>', on_click)
                except: pass
                w.bind('<Button-1>', on_click)
                w.bind('<Enter>', on_enter)
                w.bind('<Leave>', on_leave)

        self.status_lbl.config(text='Tap your seat to continue', fg=SUB)


# ═════════════════════════════════════════════════════════════════════════════
#  DISPLAY PANEL
# ═════════════════════════════════════════════════════════════════════════════
class DisplayLauncher:
    """
    Launches the Chrome/Edge kiosk display and manages raising it to the front.
    No UI of its own — fires immediately when Display is selected on the role screen.
    """
    def __init__(self, server_ip, root_widget, status_callback=None):
        self.server_ip      = server_ip
        self._root          = root_widget
        self._status_cb     = status_callback or (lambda msg, ok=True: None)
        self.browser        = find_browser()
        self._display_hwnd  = None
        self._browser_pid   = None

    def launch(self):
        if not self.browser:
            messagebox.showerror('No Browser',
                'Chrome or Edge is required to launch the display. '
                'Please install Chrome or Edge and try again.')
            return False

        sw = self._root.winfo_screenwidth()
        sh = self._root.winfo_screenheight()
        win_h = int(sh * _cfg.get('display_height_pct', 25) / 100)
        url   = f'http://{self.server_ip}:5000/'

        args = [self.browser, f'--app={url}',
                f'--window-size={sw},{win_h}', '--window-position=0,0',
                '--disable-extensions', '--disable-infobars',
                '--no-first-run', '--disable-session-crashed-bubble',
                '--disable-background-networking']
        try:
            proc = subprocess.Popen(args)
            self._browser_pid = proc.pid   # save root PID

            # Give the browser 2.5 s to create its window, then find and
            # record the HWND so the watcher doesn't have to guess later.
            self._root.after(2500, self._find_and_pin_display_hwnd)

            self._status_cb(f'✓ Display launched → {self.server_ip}:5000', True)

            # Background watcher — raises display window whenever mode goes active
            threading.Thread(target=self._mode_watcher,
                             args=(self.server_ip,), daemon=True).start()
            return True
        except Exception as e:
            messagebox.showerror('Error', str(e))
            return False

    # ── Window discovery ──────────────────────────────────────────────────

    def _enum_windows_by_pid(self, target_pids):
        """Return all top-level HWNDs whose owning process PID is in target_pids."""
        import ctypes, ctypes.wintypes
        user32   = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        found = []

        def cb(hwnd, lp):
            if not user32.IsWindowVisible(hwnd):
                return True
            pid = ctypes.wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in target_pids:
                found.append(hwnd)
            return True

        cb_t = ctypes.WINFUNCTYPE(ctypes.c_bool,
                                   ctypes.wintypes.HWND,
                                   ctypes.wintypes.LPARAM)
        user32.EnumWindows(cb_t(cb), 0)
        return found

    def _get_browser_pids(self):
        """
        Collect all PIDs in the browser process tree that started with
        self._browser_pid.  Chrome/Edge spawn many child processes, so we
        walk the full tree to make sure we find the one that owns the window.
        Uses psutil when available, falls back to a WMI/tasklist query.
        """
        root = getattr(self, '_browser_pid', None)
        if root is None:
            return set()

        try:
            import psutil
            pids = {root}
            try:
                parent = psutil.Process(root)
                for child in parent.children(recursive=True):
                    pids.add(child.pid)
            except psutil.NoSuchProcess:
                pass
            return pids
        except ImportError:
            pass

        # Fallback: use wmic to get child PIDs
        try:
            import subprocess as sp
            out = sp.check_output(
                ['wmic', 'process', 'where',
                 f'ParentProcessId={root}', 'get', 'ProcessId'],
                text=True, stderr=sp.DEVNULL)
            pids = {root}
            for line in out.splitlines():
                line = line.strip()
                if line.isdigit():
                    pids.add(int(line))
            return pids
        except Exception:
            return {root}

    def _find_and_pin_display_hwnd(self):
        """
        Called 2.5 s after launch.  Finds the browser window by PID,
        stores it in self._display_hwnd, and applies always-on-top if set.
        """
        pids   = self._get_browser_pids()
        hwnds  = self._enum_windows_by_pid(pids)

        if not hwnds:
            # Browser not found by PID — fall back to title search
            hwnds = self._find_windows_by_title(['meeting voting', 'meeting'])

        if hwnds:
            self._display_hwnd = hwnds[0]
            if _cfg.get('display_aot', True):
                self._apply_topmost(self._display_hwnd)
            self._status_cb('✓ Display pinned and ready', True)
        else:
            self._status_cb('⚠  Display window not found — will retry on next event', False)

    def _find_windows_by_title(self, keywords):
        """Return HWNDs whose title contains any of the given keywords (case-insensitive)."""
        import ctypes, ctypes.wintypes
        user32 = ctypes.windll.user32
        found  = []

        def cb(hwnd, lp):
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title_lower = buf.value.lower()
                if any(kw in title_lower for kw in keywords):
                    found.append(hwnd)
            return True

        cb_t = ctypes.WINFUNCTYPE(ctypes.c_bool,
                                   ctypes.wintypes.HWND,
                                   ctypes.wintypes.LPARAM)
        user32.EnumWindows(cb_t(cb), 0)
        return found

    def _apply_topmost(self, hwnd):
        """Set a window as always-on-top without moving or resizing it."""
        import ctypes
        HWND_TOPMOST = -1
        SWP_NOMOVE   = 0x0002
        SWP_NOSIZE   = 0x0001
        ctypes.windll.user32.SetWindowPos(
            hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)

    # ── Mode watcher & forced raise ───────────────────────────────────────

    def _mode_watcher(self, server_ip):
        """
        Poll server every 1.5 s.  The moment mode leaves idle (motion, vote,
        or timer started) raise and focus the display window immediately.
        """
        last_mode = 'idle'
        while True:
            try:
                data = http_get(f'http://{server_ip}:5000/api/state', timeout=2)
                if data:
                    mode = data.get('mode', 'idle')
                    if mode != 'idle' and last_mode == 'idle':
                        self._raise_display_window()
                    last_mode = mode
            except Exception:
                pass
            time.sleep(1.5)

    def _raise_display_window(self):
        """
        Force the display window (Chrome/Edge kiosk) to the very front,
        covering PowerPoint or any other window, the moment a motion, vote,
        or timer is activated.

        Strategy:
          1. Use the stored HWND (found by PID at launch) — most reliable.
          2. If HWND is stale/gone, re-scan by PID then by title.
          3. Use AttachThreadInput so Windows grants us foreground permission
             even when another app (e.g. PowerPoint) currently has focus.
          4. Set HWND_TOPMOST so the window stays on top until idle again.
        """
        try:
            import ctypes, ctypes.wintypes
            user32   = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32

            HWND_TOPMOST = -1
            SWP_NOMOVE   = 0x0002
            SWP_NOSIZE   = 0x0001
            SW_RESTORE   = 9

            # ── Step 1: get the HWND ──────────────────────────────────────
            hwnd = getattr(self, '_display_hwnd', None)

            # Validate — IsWindow returns 0 if the handle is stale
            if hwnd and not user32.IsWindow(hwnd):
                hwnd = None
                self._display_hwnd = None

            if not hwnd:
                # Re-scan by PID first, then title
                pids  = self._get_browser_pids()
                hwnds = self._enum_windows_by_pid(pids) if pids else []
                if not hwnds:
                    hwnds = self._find_windows_by_title(['meeting voting', 'meeting'])
                if not hwnds:
                    return   # window not found — nothing to raise
                hwnd = hwnds[0]
                self._display_hwnd = hwnd

            # ── Step 2: restore if minimised ─────────────────────────────
            user32.ShowWindow(hwnd, SW_RESTORE)

            # ── Step 3: AttachThreadInput to bypass foreground-lock ───────
            #
            # Windows blocks SetForegroundWindow when another app is active.
            # AttachThreadInput temporarily merges our thread's input queue
            # with the currently-focused thread's queue, which grants us
            # foreground permission — this is the same technique used by
            # professional automation tools and works even against PowerPoint.
            #
            fg_hwnd   = user32.GetForegroundWindow()
            fg_tid    = ctypes.wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(fg_hwnd, ctypes.byref(fg_tid))
            fg_thread = fg_tid.value

            our_thread = kernel32.GetCurrentThreadId()
            attached   = False

            if fg_thread and fg_thread != our_thread:
                user32.AttachThreadInput(our_thread, fg_thread, True)
                attached = True

            try:
                user32.SetForegroundWindow(hwnd)
                user32.BringWindowToTop(hwnd)
                user32.SetFocus(hwnd)
            finally:
                if attached:
                    user32.AttachThreadInput(our_thread, fg_thread, False)

            # ── Step 4: pin always-on-top ─────────────────────────────────
            user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE)

        except Exception:
            pass

    def _set_topmost(self):
        hwnd = getattr(self, '_display_hwnd', None)
        if hwnd:
            self._apply_topmost(hwnd)


# ═════════════════════════════════════════════════════════════════════════════
#  TIMER CONTROLS (reusable widget embedded in Secretary and Timer panels)
# ═════════════════════════════════════════════════════════════════════════════
class TimerControls(tk.Frame):
    def __init__(self, master, get_server_ip, get_default_sec=None, log_fn=None):
        super().__init__(master, bg=DARK)
        self._get_ip      = get_server_ip
        self._get_default = get_default_sec or (lambda: 180)
        self._log         = log_fn or (lambda m: None)
        self._sel_mult    = 1
        self.max_don      = 3
        self._build()

    def _build(self):
        # Live clock
        clk_row = tk.Frame(self, bg=PANEL); clk_row.pack(fill='x', pady=(0, 6))
        self.timer_clock = tk.Label(clk_row, text='—', bg=PANEL, fg=TIMER,
                                     font=('Helvetica', 26, 'bold'), padx=14, pady=4)
        self.timer_clock.pack(side='left')
        self.timer_info = tk.Label(clk_row, text='Timer not active', bg=PANEL, fg=SUB,
                                    font=('Helvetica', 10))
        self.timer_info.pack(side='left', padx=8)

        # Speaker
        spk = tk.Frame(self, bg=DARK); spk.pack(fill='x', pady=(0, 6))
        tk.Label(spk, text='SPEAKER:', bg=DARK, fg=SUB, font=('Helvetica', 9)).pack(side='left')
        self.speaker_var = tk.StringVar()
        make_entry(spk, self.speaker_var, TIMER).pack(
            side='left', fill='x', expand=True, padx=8, ipady=5)
        tk.Button(spk, text='Set', bg=PANEL, fg=TEXT, relief='flat', cursor='hand2',
                  font=('Helvetica', 10), padx=8,
                  command=self._set_speaker).pack(side='right')

        # Multiplier
        mf = tk.Frame(self, bg=DARK); mf.pack(fill='x', pady=(0, 6))
        tk.Label(mf, text='TIME:', bg=DARK, fg=SUB, font=('Helvetica', 9)).pack(side='left')
        self._mult_btns = []
        self._sel_mult = 1
        for m in [1, 2, 3, 4]:
            b = tk.Button(mf, text=f'×{m}',
                          bg=TIMER if m == 1 else PANEL,
                          fg='#000' if m == 1 else TEXT,
                          relief='flat', cursor='hand2',
                          font=('Helvetica', 11, 'bold'),
                          highlightthickness=1,
                          highlightbackground=TIMER if m == 1 else BORDER,
                          padx=10, pady=3,
                          command=lambda x=m: self._set_mult(x))
            b.pack(side='left', padx=(8 if m == 1 else 3, 0))
            self._mult_btns.append((m, b))
        self.mult_lbl = tk.Label(mf, text='= 3:00', bg=DARK, fg=TIMER, font=('Helvetica', 10))
        self.mult_lbl.pack(side='left', padx=8)

        # Action buttons  (2×2 + full-width end)
        bf = tk.Frame(self, bg=DARK); bf.pack(fill='x', pady=(0, 4))
        bf.columnconfigure(0, weight=1); bf.columnconfigure(1, weight=1)
        bf.columnconfigure(2, weight=1); bf.columnconfigure(3, weight=1)

        self._tbtn(bf, '▶ ACTIVATE', TIMER,    '#000',    0, self._activate)
        self._tbtn(bf, '▶ START',    FOR,       '#000',    1, self._start)
        self._tbtn(bf, '⏸ PAUSE',    MOTION,    '#000',    2, self._stop)
        self._tbtn(bf, '+ DONATE',   '#4040c0', TEXT,      3, self._donate)

        tk.Button(self, text='✕  END TIMER — Return to Idle', bg='#200010', fg=AGAINST,
                  font=('Helvetica', 11, 'bold'), relief='flat', cursor='hand2',
                  highlightthickness=1, highlightbackground=AGAINST,
                  activebackground=AGAINST, activeforeground='#fff',
                  command=self._end).pack(fill='x', ipady=6)

    def _tbtn(self, parent, text, bg, fg, col, cmd):
        tk.Button(parent, text=text, bg=bg, fg=fg, font=('Helvetica', 10, 'bold'),
                  relief='flat', cursor='hand2', command=cmd
                  ).grid(row=0, column=col, sticky='nsew',
                         padx=(0 if col == 0 else 3, 0), ipady=7)

    def _set_mult(self, m):
        self._sel_mult = m
        for mult, btn in self._mult_btns:
            if mult == m: btn.config(bg=TIMER, fg='#000', highlightbackground=TIMER)
            else:          btn.config(bg=PANEL, fg=TEXT,   highlightbackground=BORDER)
        default = self._get_default()
        self.mult_lbl.config(text=f'= {fmt_time(default * m)}')

    def _post(self, path, data=None):
        ip = self._get_ip()
        if not ip: return None
        r = http_post(f'http://{ip}:5000{path}', data)
        return r

    def _activate(self):
        name = self.speaker_var.get().strip()
        r = self._post('/api/timer/activate',
                       {'multiplier': self._sel_mult, 'speaker_name': name})
        if r: self._log(f'TIMER activated ×{self._sel_mult} — display taken over')
        else: self._log('ERROR activating timer')

    def _start(self):
        r = self._post('/api/timer/start')
        if r: self._log('TIMER running')

    def _stop(self):
        r = self._post('/api/timer/stop')
        if r: self._log('TIMER paused')

    def _donate(self):
        r = self._post('/api/timer/donate')
        if r and r.get('status') == 'ok':
            self._log(f'Time donated ({r.get("donations",0)} of {self.max_don})')
        elif r: self._log('Max donations reached')
        else:   self._log('ERROR donating time')

    def _end(self):
        r = self._post('/api/timer/end')
        if r: self._log('TIMER ended — idle')

    def _set_speaker(self):
        name = self.speaker_var.get().strip()
        self._post('/api/timer/set_speaker', {'speaker_name': name})

    def update_from_state(self, data):
        t   = data.get('timer', {})
        tc  = data.get('timer_config', {})
        rem = t.get('remaining_seconds', 180)
        total = t.get('total_seconds', 180) or 1
        running = t.get('running', False)
        mode    = data.get('mode', 'idle')
        self.max_don = tc.get('max_donations', 3)

        default = tc.get('default_seconds', 180)
        self.mult_lbl.config(text=f'= {fmt_time(default * self._sel_mult)}')

        if mode == 'timer' and t.get('active'):
            clr = AGAINST if rem <= 0 else (TIMER if running else SUB)
            self.timer_clock.config(text=fmt_time(rem), fg=clr)
            don = t.get('donations', 0)
            spk = t.get('speaker_name', '')
            info = (spk + ' — ' if spk else '') + \
                   (f'+{don} donation{"s" if don!=1 else ""} ({self.max_don-don} left)' if don else 'No donations')
            self.timer_info.config(text=info)
        else:
            self.timer_clock.config(text='—', fg=TIMER)
            self.timer_info.config(text='Timer not active')


# ═════════════════════════════════════════════════════════════════════════════
#  SECRETARY PANEL
# ═════════════════════════════════════════════════════════════════════════════
class SecretaryPanel(tk.Frame):
    def __init__(self, master, server_ip, on_back):
        super().__init__(master, bg=DARK)
        self.server_ip   = server_ip
        self.mode        = 'idle'
        self.member_rows = {}
        self._default_sec = 180
        self._build(on_back)
        self._start_poll()

    def _build(self, on_back):
        # Header
        hdr = tk.Frame(self, bg=DARK); hdr.pack(fill='x', padx=16, pady=(14, 0))
        tk.Button(hdr, text='← Back', bg=DARK, fg=SUB, bd=0, cursor='hand2',
                  font=('Helvetica', 10), activebackground=DARK, activeforeground=TEXT,
                  command=on_back).pack(side='left')
        tk.Label(hdr, text='SECRETARY', bg=DARK, fg=MOTION,
                 font=('Helvetica', 16, 'bold')).pack(side='left', padx=10)
        self.conn_lbl = tk.Label(hdr, text='● —', bg=DARK, fg=AGAINST, font=('Helvetica', 9))
        self.conn_lbl.pack(side='right')

        # Mode strip
        sf = tk.Frame(self, bg=PANEL); sf.pack(fill='x', padx=16, pady=(8, 0))
        self.mode_lbl = tk.Label(sf, text='STANDBY', bg=PANEL, fg=SUB,
                                  font=('Helvetica', 13, 'bold'), padx=12, pady=5)
        self.mode_lbl.pack(side='left')

        # Scrollable content
        canvas = tk.Canvas(self, bg=DARK, highlightthickness=0)
        sb     = tk.Scrollbar(self, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        inner = tk.Frame(canvas, bg=DARK)
        win_id = canvas.create_window((0, 0), window=inner, anchor='nw')
        inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfig(win_id, width=e.width))

        self._build_inner(inner)

    def _build_inner(self, p):
        # Primary mode buttons
        section_label(p, 'MODE CONTROL', MOTION)
        ctrl = tk.Frame(p, bg=DARK); ctrl.pack(fill='x', padx=16)
        for col in range(3): ctrl.columnconfigure(col, weight=1)
        self._mbtn(ctrl, '⚑\nMOTION', '#1e1500', MOTION, 0, self._do_motion)
        self._mbtn(ctrl, '✓\nSTART VOTE', '#050f28', VOTE, 1, self._do_vote)
        self._mbtn(ctrl, '✕\nCLEAR ALL', '#200010', AGAINST, 2, self._do_clear)

        # Timer section
        section_label(p, 'PUBLIC COMMENT TIMER', TIMER)
        self.timer_ctrl = TimerControls(
            p,
            get_server_ip=lambda: self.server_ip,
            get_default_sec=lambda: self._default_sec,
            log_fn=self._log
        )
        self.timer_ctrl.pack(fill='x', padx=16, pady=(0, 8))

        # Motion
        section_label(p, 'MOTION', MOTION)
        mf = tk.Frame(p, bg=PANEL); mf.pack(fill='x', padx=16)
        mf.columnconfigure(0, weight=1); mf.columnconfigure(1, weight=1)
        self.mover_lbl = self._chip(mf, 'MOVER',    '—', 0)
        self.sec_lbl   = self._chip(mf, 'SECONDER', '—', 1)

        # Vote tally
        section_label(p, 'VOTE RESULTS', VOTE)
        tf = tk.Frame(p, bg=DARK); tf.pack(fill='x', padx=16)
        for col in range(4): tf.columnconfigure(col, weight=1)
        self.t_for     = self._tally(tf, '0',   'FOR',     FOR,     0)
        self.t_against = self._tally(tf, '0',   'AGAINST', AGAINST, 1)
        self.t_abstain = self._tally(tf, '0',   'ABSTAIN', '#4a5568',2)
        self.t_voted   = self._tally(tf, '0/5', 'VOTED',   SUB,     3)

        # Individual votes
        section_label(p, 'INDIVIDUAL VOTES', SUB)
        self.member_grid = tk.Frame(p, bg=DARK)
        self.member_grid.pack(fill='x', padx=16)

        # Log
        section_label(p, 'ACTIVITY LOG', SUB)
        log_outer = tk.Frame(p, bg=PANEL)
        log_outer.pack(fill='x', padx=16, pady=(0, 16))
        self.log_text = tk.Text(log_outer, bg='#0a0c10', fg=SUB, font=('Courier', 9),
                                 relief='flat', height=5, state='disabled', highlightthickness=0)
        self.log_text.pack(fill='x', padx=8, pady=8)

    def _mbtn(self, parent, text, bg, fg, col, cmd):
        b = tk.Button(parent, text=text, bg=bg, fg=fg,
                      font=('Helvetica', 12, 'bold'), relief='flat', cursor='hand2', height=3,
                      highlightthickness=2, highlightbackground=fg,
                      activebackground=fg, activeforeground='#fff', command=cmd)
        b.grid(row=0, column=col, sticky='nsew', padx=(0 if col == 0 else 5, 0))

    def _chip(self, parent, title, value, col):
        f = tk.Frame(parent, bg='#0d1016', padx=10, pady=7)
        f.grid(row=0, column=col, sticky='nsew', padx=(0, 8 if col == 0 else 0))
        tk.Label(f, text=title, bg='#0d1016', fg=SUB, font=('Helvetica', 9)).pack(anchor='w')
        lbl = tk.Label(f, text=value, bg='#0d1016', fg=TEXT,
                       font=('Helvetica', 12, 'bold'), wraplength=240)
        lbl.pack(anchor='w')
        return lbl

    def _tally(self, parent, count, label, color, col):
        f = tk.Frame(parent, bg=DARK)
        f.grid(row=0, column=col, padx=4, pady=4)
        c = tk.Label(f, text=count, bg=PANEL, fg=color,
                     font=('Helvetica', 20, 'bold'), width=5, relief='flat',
                     highlightthickness=2, highlightbackground=color)
        c.pack()
        tk.Label(f, text=label, bg=DARK, fg=color, font=('Helvetica', 8, 'bold')).pack(pady=(2, 0))
        return c

    def _rebuild_member_rows(self, members):
        for w in self.member_grid.winfo_children(): w.destroy()
        self.member_rows = {}
        for i, m in enumerate(members):
            d = m['district']
            row = tk.Frame(self.member_grid, bg='#0d1016', padx=8, pady=5)
            row.grid(row=i // 3, column=i % 3, padx=(0, 6), pady=(0, 6), sticky='nsew')
            self.member_grid.columnconfigure(i % 3, weight=1)
            tk.Label(row, text=f'SEAT {d}',  bg='#0d1016', fg=TEXT, font=('Helvetica', 10, 'bold'), anchor='w').pack(fill='x')
            vl = tk.Label(row, text='—', bg='#0d1016', fg=SUB, font=('Helvetica', 9, 'bold'), anchor='w')
            vl.pack(fill='x')
            self.member_rows[d] = vl

    # Commands
    def _do_motion(self):
        r = http_post(f'http://{self.server_ip}:5000/api/secretary/motion')
        self._log('→ MOTION MODE' if r else 'ERROR')

    def _do_vote(self):
        r = http_post(f'http://{self.server_ip}:5000/api/secretary/vote')
        self._log('→ VOTE started' if r else 'ERROR')

    def _do_clear(self):
        r = http_post(f'http://{self.server_ip}:5000/api/secretary/clear')
        self._log('→ CLEARED — IDLE' if r else 'ERROR')

    def _log(self, msg):
        self.log_text.config(state='normal')
        self.log_text.insert('end', f'{time.strftime("%H:%M:%S")}  {msg}\n')
        self.log_text.see('end')
        self.log_text.config(state='disabled')

    # Polling
    def _start_poll(self):
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def _poll_loop(self):
        while True:
            data = http_get(f'http://{self.server_ip}:5000/api/state')
            self.after(0, self._apply, data)
            time.sleep(1.5)

    def _apply(self, data):
        if data is None:
            self.conn_lbl.config(text='● Disconnected', fg=AGAINST); return
        self.conn_lbl.config(text='● Connected', fg=FOR)

        tc = data.get('timer_config', {})
        self._default_sec = tc.get('default_seconds', 180)

        new_mode = data.get('mode', 'idle')
        if new_mode != self.mode:
            self._log(f'Mode → {new_mode.upper()}')
        self.mode = new_mode

        mlabels = {'idle':'STANDBY','motion':'MOTION MODE','vote':'VOTE IN PROGRESS','timer':'PUBLIC COMMENT'}
        mcolors = {'idle':SUB,'motion':MOTION,'vote':VOTE,'timer':TIMER}
        self.mode_lbl.config(text=mlabels.get(new_mode, new_mode.upper()),
                              fg=mcolors.get(new_mode, SUB))

        # Grey out MOTION button while in motion mode (chair cannot start a new motion)
        if self.is_president:
            in_motion = (new_mode == 'motion')
            self._btn_motion.config(
                state='disabled' if in_motion else 'normal',
                fg='#3a2800' if in_motion else MOTION,
                bg='#0f0800' if in_motion else '#1e1500',
            )

        self.timer_ctrl.update_from_state(data)

        m = data.get('motion') or {}
        self.mover_lbl.config(
            text=f"Seat {m['mover']['district']}" if m.get('mover') else '—',
            fg=MOTION if m.get('mover') else TEXT)
        self.sec_lbl.config(
            text=f"Seat {m['seconder']['district']}" if m.get('seconder') else '—',
            fg=MOTION if m.get('seconder') else TEXT)

        votes = data.get('votes', {})
        c = {'for': 0, 'against': 0, 'abstain': 0}
        for v in votes.values():
            if v and v in c: c[v] += 1
        total = c['for'] + c['against'] + c['abstain']
        self.t_for.config(text=str(c['for']))
        self.t_against.config(text=str(c['against']))
        self.t_abstain.config(text=str(c['abstain']))
        self.t_voted.config(text=f'{total}/5')

        members = data.get('members', [])
        if set(m['district'] for m in members) != set(self.member_rows.keys()):
            self._rebuild_member_rows(members)
        vc = {'for': FOR, 'against': AGAINST, 'abstain': '#4a5568'}
        vl = {'for': 'FOR ✓', 'against': 'AGAINST ✗', 'abstain': 'ABSTAIN —'}
        for m in members:
            d = m['district']
            v = votes.get(d)
            if d in self.member_rows:
                self.member_rows[d].config(text=vl.get(v,'—') if v else '—',
                                            fg=vc.get(v,SUB) if v else SUB)


# ═════════════════════════════════════════════════════════════════════════════
#  TIMER KEEPER PANEL
# ═════════════════════════════════════════════════════════════════════════════
class TimerKeeperPanel(tk.Frame):
    def __init__(self, master, server_ip, on_back):
        super().__init__(master, bg=DARK)
        self.server_ip    = server_ip
        self._default_sec = 180
        self._build(on_back)
        self._start_poll()

    def _build(self, on_back):
        hdr = tk.Frame(self, bg=DARK); hdr.pack(fill='x', padx=16, pady=(14, 0))
        tk.Button(hdr, text='← Back', bg=DARK, fg=SUB, bd=0, cursor='hand2',
                  font=('Helvetica', 10), activebackground=DARK, activeforeground=TEXT,
                  command=on_back).pack(side='left')
        tk.Label(hdr, text='TIMER KEEPER', bg=DARK, fg=TIMER,
                 font=('Helvetica', 16, 'bold')).pack(side='left', padx=10)
        self.conn_lbl = tk.Label(hdr, text='● —', bg=DARK, fg=AGAINST, font=('Helvetica', 9))
        self.conn_lbl.pack(side='right')

        sf = tk.Frame(self, bg=PANEL); sf.pack(fill='x', padx=16, pady=(8, 0))
        self.mode_lbl = tk.Label(sf, text='STANDBY', bg=PANEL, fg=SUB,
                                  font=('Helvetica', 12, 'bold'), padx=12, pady=5)
        self.mode_lbl.pack(side='left')

        section_label(self, 'PUBLIC COMMENT TIMER', TIMER)
        self.timer_ctrl = TimerControls(
            self,
            get_server_ip=lambda: self.server_ip,
            get_default_sec=lambda: self._default_sec
        )
        self.timer_ctrl.pack(fill='x', padx=16, pady=(0, 16))

    def _start_poll(self):
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def _poll_loop(self):
        while True:
            data = http_get(f'http://{self.server_ip}:5000/api/state')
            self.after(0, self._apply, data)
            time.sleep(1.5)

    def _apply(self, data):
        if data is None:
            self.conn_lbl.config(text='● Disconnected', fg=AGAINST); return
        self.conn_lbl.config(text='● Connected', fg=FOR)
        tc = data.get('timer_config', {})
        self._default_sec = tc.get('default_seconds', 180)
        new_mode = data.get('mode', 'idle')
        mlabels = {'idle':'STANDBY','motion':'MOTION MODE','vote':'VOTE IN PROGRESS','timer':'PUBLIC COMMENT'}
        mcolors = {'idle':SUB,'motion':MOTION,'vote':VOTE,'timer':TIMER}
        self.mode_lbl.config(text=mlabels.get(new_mode, new_mode.upper()),
                              fg=mcolors.get(new_mode, SUB))

        # Grey out MOTION button while in motion mode (chair cannot start a new motion)
        if self.is_president:
            in_motion = (new_mode == 'motion')
            self._btn_motion.config(
                state='disabled' if in_motion else 'normal',
                fg='#3a2800' if in_motion else MOTION,
                bg='#0f0800' if in_motion else '#1e1500',
            )
        self.timer_ctrl.update_from_state(data)


# ═════════════════════════════════════════════════════════════════════════════
#  VOTER PANEL
# ═════════════════════════════════════════════════════════════════════════════
class VoterPanel(tk.Frame):
    def __init__(self, master, server_ip, district, on_back):
        super().__init__(master, bg=DARK)
        self.server_ip   = server_ip
        self.district    = str(district)
        self.member_name = ''
        self.my_vote     = None
        self.mode        = 'idle'
        self.is_president = False
        self._default_sec  = 180
        self._build(on_back)
        self._fetch_initial_state()
        self._start_poll()

    def _build(self, on_back):
        hdr = tk.Frame(self, bg=DARK); hdr.pack(fill='x', padx=16, pady=(14, 0))
        tk.Button(hdr, text='← Back', bg=DARK, fg=SUB, bd=0, cursor='hand2',
                  font=('Helvetica', 10), activebackground=DARK, activeforeground=TEXT,
                  command=on_back).pack(side='left')
        self.name_lbl = tk.Label(hdr, text=f'SEAT {self.district}', bg=DARK, fg=ACCENT,
                                  font=('Helvetica', 16, 'bold'))
        self.name_lbl.pack(side='left', padx=10)

        # Scrollable area for voter + optional timer
        canvas = tk.Canvas(self, bg=DARK, highlightthickness=0)
        sb     = tk.Scrollbar(self, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        self._inner = tk.Frame(canvas, bg=DARK)
        win_id = canvas.create_window((0, 0), window=self._inner, anchor='nw')
        self._inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfig(win_id, width=e.width))

        self._build_voter_section()

        # ── Chair-only controls (hidden until is_president confirmed) ──
        self._chair_sep = tk.Label(self._inner, text='─── CHAIR CONTROLS ───',
                                    bg=DARK, fg='#1c2130', font=('Helvetica', 9))

        # Motion / Vote / Clear buttons
        self._chair_btn_frame = tk.Frame(self._inner, bg=DARK)
        cf = self._chair_btn_frame
        for col in range(3): cf.columnconfigure(col, weight=1)
        def _chair_btn(text, bg, fg, col, cmd):
            b = tk.Button(cf, text=text, bg=bg, fg=fg, relief='flat', cursor='hand2',
                          font=('Helvetica', 11, 'bold'), padx=8, pady=10, command=cmd)
            b.grid(row=0, column=col, sticky='nsew',
                   padx=(0 if col==0 else 6, 0))
            return b
        self._btn_motion = _chair_btn('⚑ MOTION', '#1e1500', MOTION, 0,
                                       lambda: self._chair_action('motion'))
        self._btn_vote   = _chair_btn('✓ START VOTE', '#050f28', VOTE,   1,
                                       lambda: self._chair_action('vote'))
        self._btn_clear  = _chair_btn('✕ CLEAR',    '#200010', AGAINST, 2,
                                       lambda: self._chair_action('clear'))
        self._chair_result = tk.Label(self._inner, text='', bg=DARK, fg=SUB,
                                       font=('Helvetica', 9))

        # Timer controls
        self._timer_sep = tk.Label(self._inner, text='─── CHAIR TIMER CONTROLS ───',
                                    bg=DARK, fg='#1c2130', font=('Helvetica', 9))
        self.timer_ctrl = TimerControls(
            self._inner,
            get_server_ip=lambda: self.server_ip,
            get_default_sec=lambda: self._default_sec
        )
        # All hidden initially
        self._chair_sep.pack_forget()
        self._chair_btn_frame.pack_forget()
        self._chair_result.pack_forget()
        self._timer_sep.pack_forget()
        self.timer_ctrl.pack_forget()

    def _build_voter_section(self):
        p = self._inner

        sf = tk.Frame(p, bg=PANEL); sf.pack(fill='x', padx=16, pady=(8, 0))
        self.mode_lbl = tk.Label(sf, text='STANDBY', bg=PANEL, fg=SUB,
                                  font=('Helvetica', 13, 'bold'), padx=12, pady=5)
        self.mode_lbl.pack(side='left')
        self.conn_lbl = tk.Label(sf, text='● Disconnected', bg=PANEL, fg=AGAINST,
                                  font=('Helvetica', 10), padx=12)
        self.conn_lbl.pack(side='right')

        self.dist_lbl = tk.Label(p, text=f'Seat {self.district}', bg=DARK, fg=SUB,
                                  font=('Helvetica', 11))
        self.dist_lbl.pack(anchor='w', padx=16, pady=(4, 0))

        self.vote_status = tk.Label(p, text='You have not voted yet.',
                                     bg=DARK, fg=SUB, font=('Helvetica', 11))
        self.vote_status.pack(pady=(12, 0))

        # Vote buttons
        bf = tk.Frame(p, bg=DARK); bf.pack(fill='x', padx=16, pady=(10, 0))
        for col in range(3): bf.columnconfigure(col, weight=1)
        self.btn_for     = self._vbtn(bf, '✓\nFOR',     FOR,    0, lambda: self._vote('for'))
        self.btn_against = self._vbtn(bf, '✗\nAGAINST', AGAINST,1, lambda: self._vote('against'))
        self.btn_abstain = self._vbtn(bf, '—\nABSTAIN', ABSTAIN,2, lambda: self._vote('abstain'))

        # Hotkeys
        hk_row = _cfg.get(f'hotkeys_{self.district}', {'for':'F1','against':'F2','abstain':'F3'})
        self.hk_for     = hk_row['for']
        self.hk_against = hk_row['against']
        self.hk_abstain = hk_row['abstain']
        self._bind_hotkeys()

        hf = tk.Frame(p, bg=DARK); hf.pack(fill='x', padx=16)
        for col in range(3): hf.columnconfigure(col, weight=1)
        self.hk_lf  = tk.Label(hf, text=self.hk_for,     bg=DARK, fg='#2a3555', font=('Helvetica', 9), anchor='center')
        self.hk_la  = tk.Label(hf, text=self.hk_against,  bg=DARK, fg='#2a3555', font=('Helvetica', 9), anchor='center')
        self.hk_lab = tk.Label(hf, text=self.hk_abstain,  bg=DARK, fg='#2a3555', font=('Helvetica', 9), anchor='center')
        self.hk_lf.grid(row=0,column=0,sticky='ew')
        self.hk_la.grid(row=0,column=1,sticky='ew',padx=8)
        self.hk_lab.grid(row=0,column=2,sticky='ew')

        # Hotkey edit
        tk.Button(p, text='Change Hotkeys', bg=PANEL, fg=SUB, relief='flat',
                  cursor='hand2', font=('Helvetica', 9),
                  command=self._edit_hotkeys).pack(pady=(6, 0))

        self.info_lbl = tk.Label(p, text='', bg=DARK, fg=SUB,
                                  font=('Helvetica', 11), wraplength=420, justify='center')
        self.info_lbl.pack(pady=(10, 0))

    def _vbtn(self, parent, text, color, col, cmd):
        btn = tk.Button(parent, text=text, bg=PANEL, fg=TEXT,
                        font=('Helvetica', 14, 'bold'), relief='flat', cursor='hand2',
                        activebackground=color, activeforeground='#fff', height=4,
                        command=cmd, highlightthickness=2, highlightbackground=BORDER)
        btn.grid(row=0, column=col, sticky='nsew', padx=(0 if col == 0 else 6, 0))
        btn._color = color
        return btn

    def _bind_hotkeys(self):
        """
        Bind hotkeys to the top-level window.
        Stores binding IDs so old bindings can be precisely removed —
        unbind_all() would wipe Tkinter's own internal bindings.
        """
        root = self.winfo_toplevel()
        # Remove previous hotkey bindings by ID
        for bid in getattr(self, '_hotkey_binding_ids', []):
            try: root.unbind(bid[0], bid[1])
            except: pass
        self._hotkey_binding_ids = []
        # Add new bindings, store their IDs
        for key, action in [
            (self.hk_for,     'for'),
            (self.hk_against, 'against'),
            (self.hk_abstain, 'abstain'),
        ]:
            if not key:
                continue
            seq = f'<{key}>'
            try:
                bid = root.bind(seq, lambda e, a=action: self._vote(a), add=False)
                self._hotkey_binding_ids.append((seq, bid))
            except Exception:
                pass  # invalid key name — ignore

    def _vote(self, action):
        if self.mode not in ('vote', 'motion'):
            return
        r = http_post(f'http://{self.server_ip}:5000/api/button',
                      {'district': self.district, 'button': action})
        if r:
            self.my_vote = action
            self._refresh_btns()

    def _refresh_btns(self):
        colors = {'for': FOR, 'against': AGAINST, 'abstain': ABSTAIN}
        labels = {'for': 'You voted: FOR  ✓', 'against': 'You voted: AGAINST  ✗', 'abstain': 'You voted: ABSTAIN  —'}
        v = self.my_vote
        for btn, key in [(self.btn_for,'for'),(self.btn_against,'against'),(self.btn_abstain,'abstain')]:
            if v == key:
                btn.config(bg=colors[key], fg='#fff', highlightbackground=colors[key], highlightthickness=3)
            else:
                btn.config(bg=PANEL, fg=TEXT, highlightbackground=BORDER, highlightthickness=2)
        self.vote_status.config(
            text=labels.get(v, '') if v else 'You have not voted yet.',
            fg=colors.get(v, SUB) if v else SUB)

    def _edit_hotkeys(self):
        win = tk.Toplevel(self); win.title('Hotkeys'); win.configure(bg=DARK)
        win.geometry('400x280'); win.resizable(False, False); win.grab_set()
        tk.Label(win, text='HOTKEY SETTINGS', bg=DARK, fg=ACCENT,
                 font=('Helvetica', 13, 'bold')).pack(padx=20, pady=(16, 4), anchor='w')
        tk.Label(win, text='Click LISTEN then press any key to assign it.',
                 bg=DARK, fg=SUB, font=('Helvetica', 9)).pack(padx=20, pady=(0,12), anchor='w')

        # Current working values (updated live when user listens)
        pending = {'for': self.hk_for, 'against': self.hk_against, 'abstain': self.hk_abstain}
        listen_btn_refs = {}

        def make_row(action, label, current_key):
            row = tk.Frame(win, bg=DARK); row.pack(fill='x', padx=20, pady=5)
            tk.Label(row, text=label, bg=DARK, fg=SUB,
                     font=('Helvetica', 10), width=12, anchor='w').pack(side='left')
            # Key display label
            key_lbl = tk.Label(row, text=current_key, bg=PANEL, fg=TEXT,
                                font=('Helvetica', 10, 'bold'), width=10,
                                relief='flat', padx=6, pady=4,
                                highlightthickness=1, highlightbackground=BORDER)
            key_lbl.pack(side='left', padx=8)
            # Listen button
            listen_btn = tk.Button(row, text='LISTEN', bg=PANEL, fg=TIMER,
                                    font=('Helvetica', 9, 'bold'), relief='flat',
                                    cursor='hand2', padx=10, pady=4,
                                    highlightthickness=1, highlightbackground=TIMER)
            listen_btn.pack(side='left')
            listen_btn_refs[action] = (listen_btn, key_lbl)

            def start_listen(act=action, btn=listen_btn, lbl=key_lbl):
                # Reset all other LISTEN buttons to idle state
                for a, (b, _) in listen_btn_refs.items():
                    if a != act:
                        b.config(text='LISTEN', bg=PANEL, fg=TIMER)
                # Enter listen mode on this button
                btn.config(text='● LISTENING…', bg=TIMER, fg='#000')
                # Remove any existing key listener on the popup
                try: win.unbind('<KeyPress>')
                except: pass
                def on_key(event, act=act, btn=btn, lbl=lbl):
                    key = event.keysym
                    # Ignore modifier-only keypresses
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
                # Focus the popup window itself (not a child widget)
                # so KeyPress events reach win's binding
                win.focus_set()

            listen_btn.config(command=start_listen)

        make_row('for',     'FOR key',     self.hk_for)
        make_row('against', 'AGAINST key', self.hk_against)
        make_row('abstain', 'ABSTAIN key', self.hk_abstain)

        def save():
            self.hk_for     = pending['for']
            self.hk_against = pending['against']
            self.hk_abstain = pending['abstain']
            _cfg[f'hotkeys_{self.district}'] = {
                'for': self.hk_for, 'against': self.hk_against, 'abstain': self.hk_abstain}
            save_cfg(_cfg)
            # Update the hotkey hint labels under the vote buttons
            self.hk_lf.config( text=self.hk_for)
            self.hk_la.config( text=self.hk_against)
            self.hk_lab.config(text=self.hk_abstain)
            # Rebind with the new keys — old bindings removed by ID
            self._bind_hotkeys()
            win.destroy()

        tk.Button(win, text='Save & Close', bg=ACCENT, fg='#000',
                  font=('Helvetica', 11, 'bold'), relief='flat', cursor='hand2',
                  command=save).pack(padx=20, fill='x', ipady=8, pady=(12, 0))


    def _chair_action(self, action):
        """Send a secretary/chair command (motion/vote/clear)."""
        r = http_post(f'http://{self.server_ip}:5000/api/secretary/{action}')
        if r and 'error' in r:
            self._chair_result.config(text=r['error'], fg=AGAINST)
        elif r:
            self._chair_result.config(text='', fg=SUB)

    def _fetch_initial_state(self):
        """Fetch server state immediately so president status shows without waiting for poll."""
        def do():
            data = http_get(f'http://{self.server_ip}:5000/api/state')
            if data:
                self.after(0, self._apply, data)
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
            self.conn_lbl.config(text='● Disconnected', fg=AGAINST); return
        self.conn_lbl.config(text='● Connected', fg=FOR)

        # Seat label is static — no name update needed
        members = data.get('members', [])

        # President check
        pd = str(data.get('president_district', '') or '')
        is_pres = (pd == str(self.district))
        if is_pres and not self.is_president:
            self.is_president = True
            self._chair_sep.config(fg=ACCENT)
            self._chair_sep.pack(pady=(16, 4))
            self._chair_btn_frame.pack(fill='x', padx=16, pady=(0, 4))
            self._chair_result.pack(padx=16, anchor='w')
            self._timer_sep.config(fg=TIMER)
            self._timer_sep.pack(pady=(12, 4))
            self.timer_ctrl.pack(fill='x', padx=16, pady=(0, 16))
        elif not is_pres and self.is_president:
            self.is_president = False
            self._chair_sep.pack_forget()
            self._chair_btn_frame.pack_forget()
            self._chair_result.pack_forget()
            self._timer_sep.pack_forget()
            self.timer_ctrl.pack_forget()

        tc = data.get('timer_config', {})
        self._default_sec = tc.get('default_seconds', 180)
        if self.is_president:
            self.timer_ctrl.update_from_state(data)

        new_mode = data.get('mode', 'idle')
        votes    = data.get('votes', {})

        if new_mode == 'idle' and self.mode != 'idle':
            self.my_vote = None; self._refresh_btns()
        if new_mode == 'vote':
            sv = votes.get(str(self.district))
            if sv is None and self.my_vote is not None:
                self.my_vote = None; self._refresh_btns()
        self.mode = new_mode

        mlabels = {'idle':'STANDBY','motion':'MOTION MODE','vote':'VOTE IN PROGRESS','timer':'PUBLIC COMMENT'}
        mcolors = {'idle':SUB,'motion':MOTION,'vote':VOTE,'timer':TIMER}
        self.mode_lbl.config(text=mlabels.get(new_mode, new_mode.upper()),
                              fg=mcolors.get(new_mode, SUB))

        # Grey out MOTION button while in motion mode (chair cannot start a new motion)
        if self.is_president:
            in_motion = (new_mode == 'motion')
            self._btn_motion.config(
                state='disabled' if in_motion else 'normal',
                fg='#3a2800' if in_motion else MOTION,
                bg='#0f0800' if in_motion else '#1e1500',
            )

        mo = data.get('motion', {})
        if new_mode == 'motion':
            parts = []
            if mo.get('mover'):    parts.append(f"Motion: Seat {mo['mover']['district']}")
            if mo.get('seconder'): parts.append(f"Second: Seat {mo['seconder']['district']}")
            self.info_lbl.config(text=' | '.join(parts) if parts else 'Press FOR to make or second a motion.')
        elif new_mode == 'vote':
            cast = sum(1 for v in votes.values() if v is not None)
            self.info_lbl.config(text=f'{cast} of 5 votes cast.')
        elif new_mode == 'timer':
            t = data.get('timer', {})
            rem = t.get('remaining_seconds', 0)
            self.info_lbl.config(text=f'Public comment timer: {fmt_time(rem)}')
        else:
            self.info_lbl.config(text='Waiting for secretary to start motion or vote.')


# ═════════════════════════════════════════════════════════════════════════════
#  DIAGNOSTIC PANEL
# ═════════════════════════════════════════════════════════════════════════════
class DiagnosticPanel(tk.Frame):
    """
    Shows all connected ESP32 devices (WiFi and ESPNow via serial),
    their online/offline status, and real-time button traffic.
    Clicking a device shows its live button log in a side panel.
    Rebuilds device cards only when the device list changes,
    not on every poll tick.
    """
    POLL_MS = 2000   # 2 s — faster so live traffic feels responsive

    def __init__(self, master, server_ip, on_back):
        super().__init__(master, bg=DARK)
        self.server_ip     = server_ip
        self._devices      = []
        self._state        = None
        self._selected     = None
        self._prev_actions = {}
        self._device_logs  = {}   # device_id -> [(timestamp, action), ...]
        self._card_widgets = {}   # device_id -> dict of label refs for in-place updates
        self._build(on_back)
        self._start_poll()

    # ── UI BUILD ──────────────────────────────────────────────────
    def _build(self, on_back):
        hdr = tk.Frame(self, bg=DARK); hdr.pack(fill='x', padx=16, pady=(14, 0))
        tk.Button(hdr, text='← Back', bg=DARK, fg=SUB, bd=0, cursor='hand2',
                  font=('Helvetica', 10), activebackground=DARK,
                  activeforeground=TEXT, command=on_back).pack(side='left')
        tk.Label(hdr, text='DIAGNOSTIC', bg=DARK, fg=TIMER,
                 font=('Helvetica', 16, 'bold')).pack(side='left', padx=10)
        self.conn_lbl = tk.Label(hdr, text='● —', bg=DARK, fg=AGAINST, font=('Helvetica', 9))
        self.conn_lbl.pack(side='right')

        canvas = tk.Canvas(self, bg=DARK, highlightthickness=0)
        sb = tk.Scrollbar(self, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        self._inner = tk.Frame(canvas, bg=DARK)
        win_id = canvas.create_window((0, 0), window=self._inner, anchor='nw')
        self._inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfig(win_id, width=e.width))
        self._build_inner()

    def _build_inner(self):
        p = self._inner

        # Mode strip
        sf = tk.Frame(p, bg=PANEL); sf.pack(fill='x', padx=16, pady=(12, 0))
        tk.Label(sf, text='MODE:', bg=PANEL, fg=SUB, font=('Helvetica', 9), padx=10, pady=6).pack(side='left')
        self.mode_lbl = tk.Label(sf, text='STANDBY', bg=PANEL, fg=SUB, font=('Helvetica', 13, 'bold'), padx=6)
        self.mode_lbl.pack(side='left')
        self.vote_lbl = tk.Label(sf, text='', bg=PANEL, fg=VOTE, font=('Helvetica', 10), padx=10)
        self.vote_lbl.pack(side='right')

        # Health
        tk.Label(p, text='SYSTEM HEALTH', bg=DARK, fg=TIMER, font=('Helvetica', 9)).pack(anchor='w', padx=16, pady=(12, 4))
        self.health_frame = tk.Frame(p, bg=DARK)
        self.health_frame.pack(fill='x', padx=16, pady=(0, 8))

        # Devices
        tk.Label(p, text='CONNECTED DEVICES', bg=DARK, fg=TIMER, font=('Helvetica', 9)).pack(anchor='w', padx=16, pady=(4, 4))
        self.device_frame = tk.Frame(p, bg=DARK)
        self.device_frame.pack(fill='x', padx=16, pady=(0, 4))

        # Detail placeholder
        self.detail_outer = tk.Frame(p, bg=PANEL, highlightthickness=1, highlightbackground=TIMER)

        # Activity log
        tk.Label(p, text='BUTTON ACTIVITY LOG', bg=DARK, fg=TIMER, font=('Helvetica', 9)).pack(anchor='w', padx=16, pady=(8, 4))
        log_outer = tk.Frame(p, bg=PANEL)
        log_outer.pack(fill='x', padx=16, pady=(0, 8))
        self.log_text = tk.Text(log_outer, bg='#0a0c10', fg=SUB, font=('Courier', 9),
                                 relief='flat', height=6, state='disabled', highlightthickness=0)
        self.log_text.pack(fill='x', padx=8, pady=8)
        self.log_text.tag_config('ok',    foreground=FOR)
        self.log_text.tag_config('bad',   foreground=AGAINST)
        self.log_text.tag_config('warn',  foreground=MOTION)
        self.log_text.tag_config('vote',  foreground=VOTE)
        self.log_text.tag_config('timer', foreground=TIMER)

        # Manual test buttons
        tk.Label(p, text='MANUAL TESTS', bg=DARK, fg=TIMER, font=('Helvetica', 9)).pack(anchor='w', padx=16, pady=(4, 4))
        tf = tk.Frame(p, bg=DARK); tf.pack(fill='x', padx=16, pady=(0, 16))
        for col in range(3): tf.columnconfigure(col, weight=1)
        tests = [
            ('⚑ TEST MOTION', '#1e1500', MOTION, '/api/secretary/motion', 'motion'),
            ('✓ TEST VOTE',   '#050f28', VOTE,   '/api/secretary/vote',   'vote'),
            ('✕ CLEAR ALL',   '#200010', AGAINST,'/api/secretary/clear',  'clear'),
        ]
        for col, (text, bg, fg, path, label) in enumerate(tests):
            tk.Button(tf, text=text, bg=bg, fg=fg, relief='flat', cursor='hand2',
                      font=('Helvetica', 10, 'bold'),
                      command=lambda p=path, l=label: self._test_post(p, l)
                      ).grid(row=0, column=col, sticky='nsew',
                             padx=(0 if col==0 else 4, 0), ipady=6)

    # ── Helpers ───────────────────────────────────────────────────
    def _log(self, msg, tag=''):
        self.log_text.config(state='normal')
        self.log_text.insert('end', time.strftime('%H:%M:%S') + '  ' + str(msg) + '\n', tag)
        self.log_text.see('end')
        self.log_text.config(state='disabled')

    def _test_post(self, path, label):
        r = http_post(f'http://{self.server_ip}:5000{path}')
        self._log(f'TEST {label.upper()} → {"OK" if r else "FAILED"}',
                  'ok' if r else 'bad')

    def _action_color(self, action):
        a = (action or '').lower()
        if 'for'     in a: return FOR
        if 'against' in a: return AGAINST
        if 'abstain' in a: return ABSTAIN
        if 'motion'  in a: return MOTION
        if 'vote'    in a: return VOTE
        if a and a != '—': return TIMER
        return SUB

    def _device_label(self, d):
        dtype = d.get('type', '')
        seat  = d.get('seat')
        if dtype == 'chair': return '★ Chair (Seat 3)'
        if dtype == 'seat':  return f'Seat {seat}'
        if dtype == 'timer': return 'Timer Keeper'
        return dtype.title()

    # ── Health checks ─────────────────────────────────────────────
    def _rebuild_health(self):
        for w in self.health_frame.winfo_children(): w.destroy()
        self.health_frame.columnconfigure(0, weight=1)
        self.health_frame.columnconfigure(1, weight=1)

        checks = []
        checks.append(('OK', 'Server Online', f'{self.server_ip}:5000'))

        chair = next((d for d in self._devices if d.get('type')=='chair' and d.get('online')), None)
        checks.append(('OK' if chair else 'FAIL', 'Chair Online' if chair else 'Chair Offline',
                       chair['ip'] if chair else 'Not connected'))

        for n in [1, 2, 4, 5]:
            seat = next((d for d in self._devices
                         if d.get('type')=='seat' and d.get('seat')==n and d.get('online')), None)
            checks.append(('OK' if seat else 'FAIL',
                           f'Seat {n} Online' if seat else f'Seat {n} Offline',
                           seat['ip'] if seat else 'Not connected'))

        tmr = next((d for d in self._devices if d.get('type')=='timer' and d.get('online')), None)
        checks.append(('OK', 'Timer Keeper Online' if tmr else 'Timer Keeper Offline',
                       tmr['ip'] if tmr else 'Optional'))

        icons = {'OK': ('🟢', FOR), 'FAIL': ('🔴', AGAINST)}
        for i, (status, text, sub) in enumerate(checks):
            row, col = divmod(i, 2)
            icon, color = icons[status]
            f = tk.Frame(self.health_frame, bg='#0a0c12',
                         highlightthickness=1, highlightbackground=color)
            f.grid(row=row, column=col, sticky='nsew',
                   padx=(0, 6 if col==0 else 0), pady=(0, 5), ipadx=6, ipady=4)
            top = tk.Frame(f, bg='#0a0c12'); top.pack(anchor='w', padx=8, pady=(6,2))
            tk.Label(top, text=icon, bg='#0a0c12', font=('Helvetica', 12)).pack(side='left')
            tk.Label(top, text=text, bg='#0a0c12', fg=color,
                     font=('Helvetica', 10, 'bold')).pack(side='left', padx=4)
            if sub:
                tk.Label(f, text=sub, bg='#0a0c12', fg=SUB,
                         font=('Helvetica', 8)).pack(anchor='w', padx=8, pady=(0,6))

    # ── Device cards ──────────────────────────────────────────────
    def _rebuild_devices(self):
        for w in self.device_frame.winfo_children(): w.destroy()
        self._card_widgets = {}

        if not self._devices:
            tk.Label(self.device_frame,
                     text='No ESP32 devices seen yet. Press a button on any ESP32 unit to register it.',
                     bg=DARK, fg=SUB, font=('Helvetica', 10),
                     wraplength=360).pack(anchor='w', pady=4)
            return

        for d in self._devices:
            online  = d.get('online', False)
            color   = FOR if online else AGAINST
            ago     = d.get('last_seen_ago', 0)
            ago_str = ('just now' if ago < 5 else
                       f'{int(ago)}s ago' if ago < 60 else f'{int(ago//60)}m ago')
            action  = d.get('last_action', '—')
            is_sel  = (d['device_id'] == self._selected)
            did     = d['device_id']

            card = tk.Frame(self.device_frame, bg=PANEL, cursor='hand2',
                            highlightthickness=2,
                            highlightbackground=TIMER if is_sel else (color if online else BORDER))
            card.pack(fill='x', pady=(0, 6))

            strip = tk.Frame(card, bg=color, width=4)
            strip.pack(side='left', fill='y')

            info = tk.Frame(card, bg=PANEL)
            info.pack(side='left', fill='x', expand=True, padx=10, pady=8)

            top = tk.Frame(info, bg=PANEL); top.pack(fill='x')
            tk.Label(top, text=self._device_label(d), bg=PANEL, fg=color,
                     font=('Helvetica', 12, 'bold')).pack(side='left')
            status_lbl = tk.Label(top, text='● ONLINE' if online else '○ OFFLINE',
                                   bg=PANEL, fg=color, font=('Helvetica', 8, 'bold'))
            status_lbl.pack(side='right')

            seen_lbl = tk.Label(info,
                                text=f'IP: {d.get("ip","?")}   Seen: {ago_str}   ID: {did}',
                                bg=PANEL, fg=SUB, font=('Helvetica', 8))
            seen_lbl.pack(anchor='w')
            action_lbl = tk.Label(info, text=action.upper(), bg=PANEL,
                                   fg=self._action_color(action),
                                   font=('Helvetica', 9, 'bold'))
            action_lbl.pack(anchor='w', pady=(2, 0))

            # Store widget refs for in-place update
            self._card_widgets[did] = {
                'card': card, 'strip': strip,
                'status': status_lbl, 'seen': seen_lbl, 'action': action_lbl,
            }

            def on_click(e, d_id=did): self._select_device(d_id)
            for w in [card, strip, info] + list(info.winfo_children()) + list(top.winfo_children()):
                try: w.bind('<Button-1>', on_click)
                except: pass

    # ── Device detail ─────────────────────────────────────────────
    def _select_device(self, device_id):
        if self._selected == device_id:
            self._selected = None
            self.detail_outer.pack_forget()
        else:
            self._selected = device_id
            self._rebuild_detail()
        self._rebuild_devices()

    def _rebuild_detail(self):
        d = next((x for x in self._devices if x['device_id'] == self._selected), None)
        if not d: return

        for w in self.detail_outer.winfo_children(): w.destroy()
        self.detail_outer.pack(fill='x', padx=16, pady=(0, 8), after=self.device_frame)

        hdr = tk.Frame(self.detail_outer, bg=PANEL)
        hdr.pack(fill='x', padx=12, pady=(10, 6))
        tk.Label(hdr, text=f'{self._device_label(d)} — Live Traffic',
                 bg=PANEL, fg=TIMER, font=('Helvetica', 12, 'bold')).pack(side='left')
        tk.Button(hdr, text='✕ Close', bg=PANEL, fg=SUB, bd=0, cursor='hand2',
                  font=('Helvetica', 10),
                  command=lambda: self._select_device(self._selected)).pack(side='right')

        # Static device info
        for lbl, val in [
            ('Device ID',   d['device_id']),
            ('IP / Source', d.get('ip', '—')),
            ('Firmware',    d.get('firmware', '—')),
            ('Status',      '● Online' if d.get('online') else '○ Offline'),
            ('Last Action', d.get('last_action', '—')),
        ]:
            rf = tk.Frame(self.detail_outer, bg=PANEL); rf.pack(fill='x', padx=12, pady=2)
            tk.Label(rf, text=lbl+':', bg=PANEL, fg=SUB,
                     font=('Helvetica', 9), width=14, anchor='w').pack(side='left')
            tk.Label(rf, text=val, bg=PANEL, fg=TEXT,
                     font=('Courier', 9)).pack(side='left')

        # Live button log (updated in-place by _update_detail_log)
        tk.Label(self.detail_outer, text='LIVE BUTTON TRAFFIC:',
                 bg=PANEL, fg=TIMER, font=('Helvetica', 8, 'bold')
                 ).pack(anchor='w', padx=12, pady=(10, 2))
        self._detail_log_frame = tk.Frame(self.detail_outer, bg=PANEL)
        self._detail_log_frame.pack(fill='x', padx=12, pady=(0, 10))
        self._update_detail_log()

    # ── In-place device label update (no widget destroy) ─────────
    def _update_device_labels(self):
        """Update text/colors in existing device cards without rebuilding them."""
        for d in self._devices:
            did  = d['device_id']
            refs = self._card_widgets.get(did)
            if not refs: continue
            online  = d.get('online', False)
            color   = FOR if online else AGAINST
            ago     = d.get('last_seen_ago', 0)
            ago_str = ('just now' if ago < 5 else
                       f'{int(ago)}s ago' if ago < 60 else f'{int(ago//60)}m ago')
            action  = d.get('last_action', '—')
            is_sel  = (did == self._selected)
            refs['card'].config(
                highlightbackground=TIMER if is_sel else (color if online else BORDER))
            refs['strip'].config(bg=color)
            refs['status'].config(text='● ONLINE' if online else '○ OFFLINE', fg=color)
            refs['seen'].config(text=f'IP: {d.get("ip","?")}   Seen: {ago_str}   ID: {did}')
            refs['action'].config(text=action.upper(), fg=self._action_color(action))

    def _update_detail_log(self):
        """Refresh just the log list inside the detail panel."""
        if not hasattr(self, '_detail_log_frame'): return
        for w in self._detail_log_frame.winfo_children(): w.destroy()
        did  = self._selected
        log  = list(reversed(self._device_logs.get(did, [])))
        if not log:
            tk.Label(self._detail_log_frame, text='No activity yet.',
                     bg=PANEL, fg=SUB, font=('Helvetica', 9)).pack(anchor='w', padx=4)
            return
        for ts, ac in log[:20]:
            rf = tk.Frame(self._detail_log_frame, bg=PANEL)
            rf.pack(fill='x', pady=1)
            tk.Label(rf, text=ts, bg=PANEL, fg=SUB,
                     font=('Courier', 8), width=10).pack(side='left')
            tk.Label(rf, text=ac.upper(), bg=PANEL,
                     fg=self._action_color(ac),
                     font=('Helvetica', 9, 'bold')).pack(side='left', padx=6)

    # ── Polling ───────────────────────────────────────────────────
    def _start_poll(self):
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def _poll_loop(self):
        while True:
            devices = http_get(f'http://{self.server_ip}:5000/api/devices')
            state   = http_get(f'http://{self.server_ip}:5000/api/state')
            self.after(0, self._apply, devices, state)
            time.sleep(self.POLL_MS / 1000)

    def _apply(self, devices, state):
        if devices is None:
            self.conn_lbl.config(text='● Disconnected', fg=AGAINST)
            return
        self.conn_lbl.config(text='● Connected', fg=FOR)

        # ── Detect new button presses and log them ────────────────
        for d in devices:
            did    = d['device_id']
            action = d.get('last_action', '')
            if action and action != '—' and action != self._prev_actions.get(did, ''):
                name   = self._device_label(d)
                ac_tag = ('ok'   if 'for'     in action else
                          'bad'  if 'against' in action else
                          'warn' if 'abstain' in action or 'motion' in action else
                          'vote' if 'vote'    in action else 'timer')
                self._log(f'{name} → {action.upper()}', ac_tag)
                # Append to per-device live log
                if did not in self._device_logs:
                    self._device_logs[did] = []
                ts = time.strftime('%H:%M:%S')
                self._device_logs[did].append((ts, action))
                self._device_logs[did] = self._device_logs[did][-30:]

        self._prev_actions = {d['device_id']: d.get('last_action', '') for d in devices}

        # ── Update mode strip (always, no widget rebuild) ─────────
        self._state = state
        if state:
            mode = state.get('mode', 'idle')
            mlabels = {'idle':'STANDBY','motion':'MOTION MODE',
                       'vote':'VOTE IN PROGRESS','timer':'PUBLIC COMMENT'}
            mcolors = {'idle':SUB,'motion':MOTION,'vote':VOTE,'timer':TIMER}
            self.mode_lbl.config(text=mlabels.get(mode, mode.upper()),
                                  fg=mcolors.get(mode, SUB))
            if mode == 'vote':
                cast = sum(1 for v in state.get('votes', {}).values() if v)
                self.vote_lbl.config(text=f'{cast}/5 votes cast', fg=VOTE)
            else:
                self.vote_lbl.config(text='')

        # ── Only rebuild device cards when the set of devices changes ──
        prev_ids = [d['device_id'] for d in self._devices]
        new_ids  = [d['device_id'] for d in devices]
        self._devices = devices

        devices_changed = (prev_ids != new_ids)

        if devices_changed:
            self._rebuild_devices()

        # Health only rebuilds when online status of any device changes
        new_health_sig = tuple(
            (d['device_id'], d.get('online', False)) for d in devices)
        if new_health_sig != getattr(self, '_last_health_sig', None):
            self._last_health_sig = new_health_sig
            self._rebuild_health()

        if not devices_changed:
            self._update_device_labels()

        # Detail panel: update log in-place, never rebuild the whole panel
        if self._selected:
            self._update_detail_log()


# ═════════════════════════════════════════════════════════════════════════════
#  MAIN APPLICATION
# ═════════════════════════════════════════════════════════════════════════════
_cfg = load_cfg()

class MeetingApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f'Meeting Voting System {VERSION}')
        self.configure(bg=DARK)
        self.resizable(True, True)
        self.minsize(480, 560)
        W, H = 520, 640
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f'{W}x{H}+{(sw-W)//2}+{(sh-H)//2}')

        self._current_frame = None
        self._server_ip     = _cfg.get('server_ip', '')
        # Always open to voter home — it handles discovery itself
        self._show_voter_home()

    def _swap(self, frame):
        if self._current_frame:
            self._current_frame.pack_forget()
        self._current_frame = frame
        frame.pack(fill='both', expand=True)

    def _show_role_select(self):
        frame = RoleSelectFrame(self, self._on_role)
        saved_ip = _cfg.get('server_ip', '')
        frame.set_ip(saved_ip)
        self._swap(frame)
        self._role_frame = frame
        # If no saved IP, kick off auto-detect automatically
        if not saved_ip:
            self.after(400, frame._start_detect)

    def _on_role(self, role):
        ip = self._role_frame.get_ip().strip()
        if not ip:
            # Try one more quick detect before warning
            self._role_frame._detect_status.config(
                text='No IP set — click Auto-Detect or enter manually', fg=AGAINST)
            self._role_frame._start_detect()
            return
        _cfg['server_ip'] = ip
        _cfg['last_role'] = role
        save_cfg(_cfg)

        if role == 'display':
            self._launch_display(ip)
        elif role == 'secretary':
            self._swap(SecretaryPanel(self, ip, self._show_role_select))
        elif role == 'timer':
            self._swap(TimerKeeperPanel(self, ip, self._show_role_select))
        elif role == 'voter':
            self._show_seat_select(ip)
        elif role == 'diagnostic':
            self._swap(DiagnosticPanel(self, ip, self._show_role_select))

    def _launch_display(self, ip):
        """Launch the kiosk display immediately — no intermediate screen."""
        if not hasattr(self, '_display_launcher') or self._display_launcher is None:
            self._display_launcher = DisplayLauncher(
                server_ip=ip,
                root_widget=self,
                status_callback=self._on_display_status
            )
        else:
            # Already exists — just re-show the role screen which shows status
            pass

        # Show role select screen so user can see status and switch roles
        self._show_role_select()

        # Fire the launch after role screen is drawn
        self.after(100, lambda: self._display_launcher.launch() if self._display_launcher else None)

    def _on_display_status(self, msg, ok=True):
        """Update the role select screen's detect status line with display feedback."""
        try:
            if hasattr(self, '_role_frame') and self._role_frame:
                color = FOR if ok else AGAINST
                self._role_frame._detect_status.config(text=f'Display: {msg}', fg=color)
        except Exception:
            pass

    def _show_voter_home(self):
        """Open to seat select. Auto-discovers server if no IP saved yet."""
        ip = self._server_ip or _cfg.get('server_ip', '')
        frame = SeatSelectFrame(
            self, ip or '',
            on_select = lambda d: self._on_district(ip or '', d),
            on_back   = self._show_role_select,
            show_settings_btn = True,
            on_settings = self._show_role_select,
        )
        self._swap(frame)
        # If no IP yet, auto-discover in background
        if not ip:
            self.after(300, frame._start_detect_for_voter)

    def _show_seat_select(self, ip):
        frame = SeatSelectFrame(self, ip,
                                    on_select=lambda d: self._on_district(ip, d),
                                    on_back=self._show_role_select)
        self._swap(frame)

    def _on_district(self, ip, district):
        _cfg['last_district'] = district
        save_cfg(_cfg)
        self._swap(VoterPanel(self, ip, district, self._show_role_select))



