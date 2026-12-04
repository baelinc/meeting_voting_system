"""
Meeting Voting System v2.0
Designed by Johnathan Evans

MeetingVotingSystem.exe
─────────────────
Pure Tkinter display — no browser required.
Visually polished: canvas-drawn cards with glow effects, gradients,
large vote symbols, animated mode badge, smooth layout.
"""

import sys, os, json, threading, time, math
import tkinter as tk
from tkinter import ttk

# ── PyInstaller compatibility ─────────────────────────────────────
# When frozen as an EXE, files are extracted to sys._MEIPASS.
# When running as a .py script, fall back to the source tree.
def resource_path(relative_path):
    try:
        base = sys._MEIPASS          # PyInstaller frozen bundle
    except AttributeError:
        base = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    return os.path.join(base, relative_path)

BASE_DIR    = resource_path('')
DISPLAY_DIR = resource_path('display')
# When running as a PyInstaller EXE, __file__ points to a temp folder
# that is deleted on exit. Use the folder containing the EXE instead.
# When running as a plain .py script, use the script's own directory.
def _get_cfg_dir():
    if getattr(sys, 'frozen', False):
        # Running as bundled EXE — save next to the .exe
        return os.path.dirname(sys.executable)
    else:
        # Running as script — save next to display_native.py
        return os.path.dirname(os.path.abspath(__file__))

CFG_PATH = os.path.join(_get_cfg_dir(), 'display_native_config.json')

# Add bundle root to path so core modules can be imported
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.state_manager   import StateManager
from core.server          import create_server
from core.serial_listener import SerialListener
from core.hotspot         import HotspotManager

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

def load_cfg():
    try:
        with open(CFG_PATH) as f: return json.load(f)
    except: return {}

def save_cfg(d):
    try:
        with open(CFG_PATH, 'w') as f: json.dump(d, f, indent=2)
    except: pass

# ── Palette ───────────────────────────────────────────────────────
BG       = '#08090d'
PANEL    = '#0f1117'
PANEL2   = '#13161e'
BORDER   = '#1c2130'
BORDER2  = '#252d40'
TEXT     = '#f0f2f7'
SUB      = '#6b7589'
DIM      = '#2a3040'
ACCENT   = '#d4a843'
FOR_C    = '#1fbe5a'
AGAINST_C= '#e63b3b'
ABSTAIN_C= '#4a5568'
MOTION_C = '#f0a000'
VOTE_C   = '#3a7ef5'
TIMER_C  = '#22d3ee'

MODE_COLOR = {'idle': SUB, 'motion': MOTION_C, 'vote': VOTE_C, 'timer': TIMER_C}
MODE_LABEL = {'idle': 'STANDBY', 'motion': 'MOTION MODE',
              'vote': 'VOTE IN PROGRESS', 'timer': 'PUBLIC COMMENT'}
VOTE_COLOR = {'for': FOR_C, 'against': AGAINST_C, 'abstain': ABSTAIN_C}
VOTE_ICON  = {'for': '✓', 'against': '✗', 'abstain': '—'}

def hex_to_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def blend(c1, c2, t):
    r1,g1,b1 = hex_to_rgb(c1)
    r2,g2,b2 = hex_to_rgb(c2)
    return '#{:02x}{:02x}{:02x}'.format(
        int(r1+(r2-r1)*t), int(g1+(g2-g1)*t), int(b1+(b2-b1)*t))

def fmt_time(s):
    s = max(0, int(s))
    return f'{s//60}:{s%60:02d}'


class SeatCard(tk.Canvas):
    """
    Canvas-drawn seat card with rounded rectangle, glow border,
    large vote circle, seat label, and animated state transitions.
    """
    RADIUS = 12

    def __init__(self, parent, seat_num, **kw):
        super().__init__(parent, bg=BG, highlightthickness=0, **kw)
        self.seat_num    = seat_num
        self._vote       = None
        self._mode       = 'idle'
        self._name_getter = None   # callable() -> str, set by DisplayNativeApp
        self.bind('<Configure>', self._redraw)

    def set_state(self, vote, mode):
        changed = (vote != self._vote or mode != self._mode)
        self._vote = vote
        self._mode = mode
        if changed:
            self._redraw()

    def _redraw(self, event=None):
        self.delete('all')
        W = self.winfo_width()
        H = self.winfo_height()
        if W < 10 or H < 10:
            return

        vote     = self._vote
        mode     = self._mode
        is_vote  = (mode in ('vote', 'motion'))
        has_vote = is_vote and vote

        # ── Card background ───────────────────────────────────────
        border_w   = 3 if has_vote else 1
        border_col = VOTE_COLOR[vote] if has_vote else BORDER2
        bg_col     = blend(PANEL, VOTE_COLOR[vote], 0.1) if has_vote else PANEL
        pad        = border_w + 1

        self.create_rectangle(pad, pad, W-pad, H-pad,
                              fill=bg_col, outline=border_col, width=border_w)

        # Top accent bar
        if has_vote:
            bar_h = max(8, H // 10)
            self.create_rectangle(pad, pad, W-pad, pad + bar_h,
                                  fill=VOTE_COLOR[vote], outline='')

        # ── Vote circle ───────────────────────────────────────────
        # Sits in the upper 65% of the card — large and easy to read
        cx     = W // 2
        cy     = int(H * 0.42)
        # Radius sized to the smaller dimension so it fits in both
        # portrait and landscape orientations
        radius = int(min(W * 0.34, H * 0.30))

        if has_vote:
            vc = VOTE_COLOR[vote]
            # Glow rings
            for ri, alpha in [(radius+16, 0.05), (radius+9, 0.11), (radius+3, 0.20)]:
                gc = blend(BG, vc, alpha)
                self.create_oval(cx-ri, cy-ri, cx+ri, cy+ri,
                                 fill=gc, outline='')
            # Solid circle
            self.create_oval(cx-radius, cy-radius, cx+radius, cy+radius,
                             fill=vc, outline=vc, width=2)
            # Icon — sized to circle
            icon_size = max(14, int(radius * 0.95))
            self.create_text(cx, cy, text=VOTE_ICON[vote],
                             fill='white',
                             font=('Helvetica', icon_size, 'bold'))
        else:
            # Empty circle, dim
            self.create_oval(cx-radius, cy-radius, cx+radius, cy+radius,
                             fill='', outline=DIM, width=2)

        # ── Labels ────────────────────────────────────────────────
        # Seat name — split first/last onto two lines
        seat_size  = max(10, int(min(W, H) * 0.10))
        full_name  = self._name_getter() if self._name_getter else f'SEAT {self.seat_num}'
        parts      = full_name.strip().split(None, 1)  # split on first space only
        first_name = parts[0] if parts else full_name
        last_name  = parts[1] if len(parts) > 1 else ''
        line_gap   = seat_size + 4
        name_y     = int(H * 0.74) if last_name else int(H * 0.77)

        self.create_text(cx, name_y,
                         text=first_name,
                         fill=TEXT if has_vote else SUB,
                         font=('Helvetica', seat_size, 'bold'))
        if last_name:
            self.create_text(cx, name_y + line_gap,
                             text=last_name,
                             fill=TEXT if has_vote else SUB,
                             font=('Helvetica', seat_size, 'bold'))

        # Vote label under name
        if has_vote:
            vote_size = max(8, int(seat_size * 0.78))
            vote_y    = name_y + (line_gap if last_name else 0) + seat_size + 5
            self.create_text(cx, vote_y,
                             text=vote.upper(),
                             fill=VOTE_COLOR[vote],
                             font=('Helvetica', vote_size, 'bold'))

    def _rounded_rect(self, x0, y0, x1, y1, r, **kw):
        self.create_arc(x0, y0, x0+2*r, y0+2*r, start=90,  extent=90,  style='pieslice', **kw)
        self.create_arc(x1-2*r, y0, x1, y0+2*r, start=0,   extent=90,  style='pieslice', **kw)
        self.create_arc(x0, y1-2*r, x0+2*r, y1, start=180, extent=90,  style='pieslice', **kw)
        self.create_arc(x1-2*r, y1-2*r, x1, y1, start=270, extent=90,  style='pieslice', **kw)
        self.create_rectangle(x0+r, y0, x1-r, y1, **kw)
        self.create_rectangle(x0, y0+r, x1, y1-r, **kw)


class DisplayNativeApp:

    def __init__(self):
        self.cfg        = load_cfg()
        self.state_mgr  = StateManager()
        # Restore saved boards config into state manager
        if 'boards' in self.cfg:
            self.state_mgr.config['boards'] = self.cfg['boards']
        if 'active_board' in self.cfg:
            self.state_mgr.config['active_board'] = self.cfg['active_board']
        self.hotspot    = HotspotManager(on_status=self._on_hotspot_status)
        self.serial     = SerialListener(
            on_message      = self._on_serial_message,
            on_connected    = self._on_serial_connected,
            on_disconnected = self._on_serial_disconnected,
            on_port_needed  = self._on_port_needed,
            saved_port      = self.cfg.get('com_port'),
        )
        self._current_state = None
        self._blink_on      = True
        self._app_server    = None
        self._timer_pct          = 1.0
        self._timer_rem          = 0       # remaining seconds
        self._timer_expired      = False
        self._timer_win          = None    # Toplevel floating timer window
        self._timer_win_front    = False   # True = timer window is the active foreground window
        self._timer_was_active   = False
        self._main_win_minimized = False
        self._timer_pushed_hwnd      = None   # kept for compat
        self._timer_pushed_rect      = None
        self._timer_pushed_maximized = False
        self._timer_pushed_state     = None   # main window state before timer
        self._timer_pushed_geom      = None   # main window geometry before timer
        self._timer_shown_once       = False
        self._prev_mode     = 'idle'   # track mode transitions for window management
        self._mirror_wins   = []       # Toplevel windows on secondary screens
        self._prev_hwnd     = None     # HWND of window that was foreground before we took over
        self._board_selected = False   # False = show board selector, True = meeting active
        self._active_board   = 'council'  # 'council' or 'landuse'

        self.state_mgr.add_listener(self._on_state_update)
        self._build_ui()

    # ── BOARD SELECTOR & SETTINGS ────────────────────────────────
    def _build_board_selector(self):
        """Full-screen board selector shown on startup and when returning to idle."""
        self.board_selector = tk.Frame(self.root, bg=BG)

        # City name
        tk.Label(self.board_selector,
                 text='CITY  OF  SULPHUR',
                 bg=BG, fg=ACCENT,
                 font=('Helvetica', 18, 'bold'),
                 ).pack(pady=(40, 4))
        tk.Label(self.board_selector,
                 text='SELECT MEETING TYPE',
                 bg=BG, fg=SUB,
                 font=('Helvetica', 12)).pack(pady=(0, 40))

        btn_frame = tk.Frame(self.board_selector, bg=BG)
        btn_frame.pack(expand=True)

        def make_board_btn(parent, label, sub, board_id, color):
            # Use a real tk.Button — guaranteed to fire on click, no binding issues
            btn = tk.Button(
                parent,
                text=f'{label}\n{sub}',
                bg=PANEL,
                fg=color,
                activebackground=blend(PANEL, color, 0.18),
                activeforeground=color,
                font=('Helvetica', 26, 'bold'),
                relief='flat',
                bd=0,
                cursor='hand2',
                highlightthickness=2,
                highlightbackground=color,
                highlightcolor=color,
                padx=40,
                pady=24,
                wraplength=300,
                justify='center',
                command=lambda bid=board_id: self._select_board(bid),
            )
            btn.pack(side='left', padx=30)

        self._btn_frame = btn_frame   # save ref for rebuilding
        self._make_board_btn = make_board_btn
        self._rebuild_board_buttons()

        # Cog settings button bottom-right
        cog_frame = tk.Frame(self.board_selector, bg=BG)
        cog_frame.pack(side='bottom', fill='x', pady=8, padx=16)
        self._cog_btn_selector = tk.Label(cog_frame,
                 text='⚙  Settings',
                 bg=BG, fg=SUB, cursor='hand2',
                 font=('Helvetica', 11))
        self._cog_btn_selector.pack(side='right')
        self._cog_btn_selector.bind('<Button-1>', lambda e: self._show_settings())
        self._cog_btn_selector.bind('<Enter>',    lambda e: self._cog_btn_selector.config(fg=ACCENT))
        self._cog_btn_selector.bind('<Leave>',    lambda e: self._cog_btn_selector.config(fg=SUB))

    def _rebuild_board_buttons(self):
        """Rebuild the board selector buttons from current config.
        Called on startup and whenever board names are saved."""
        if not hasattr(self, '_btn_frame'): return
        # Clear existing buttons
        for w in self._btn_frame.winfo_children():
            w.destroy()
        # Get boards from config
        boards = self.state_mgr.config.get('boards', {})
        # Color cycle for dynamic boards
        colors = [VOTE_C, MOTION_C, TIMER_C, FOR_C, AGAINST_C, ACCENT]
        for i, (board_id, board_data) in enumerate(boards.items()):
            org  = board_data.get('org_name', board_id.upper())
            color = colors[i % len(colors)]
            self._make_board_btn(self._btn_frame, org, board_id.replace('_',' ').title(),
                                 board_id, color)

    def _build_settings_overlay(self):
        """Settings panel — fully dynamic, one tab per board."""
        from tkinter import ttk as _ttk
        self.settings_overlay = tk.Toplevel(self.root)
        self.settings_overlay.title('Meeting Settings')
        self.settings_overlay.configure(bg=BG)
        self.settings_overlay.geometry('720x600')
        self.settings_overlay.resizable(True, True)
        self.settings_overlay.withdraw()
        self.settings_overlay.protocol('WM_DELETE_WINDOW', self._hide_settings)

        def center():
            self.settings_overlay.update_idletasks()
            pw = self.root.winfo_x() + self.root.winfo_width()//2
            ph = self.root.winfo_y() + self.root.winfo_height()//2
            w, h = 720, 600
            self.settings_overlay.geometry(f'{w}x{h}+{pw-w//2}+{ph-h//2}')
        self.settings_overlay._center = center

        # ── Header ────────────────────────────────────────────────
        hdr = tk.Frame(self.settings_overlay, bg=PANEL)
        hdr.pack(fill='x')
        tk.Label(hdr, text='⚙  MEETING SETTINGS',
                 bg=PANEL, fg=ACCENT,
                 font=('Helvetica', 13, 'bold'),
                 padx=16, pady=10).pack(side='left')
        tk.Button(hdr, text='✕ Close', bg=PANEL, fg=SUB,
                  font=('Helvetica', 10), relief='flat', cursor='hand2',
                  command=self._hide_settings).pack(side='right', padx=10)

        # ── Notebook ──────────────────────────────────────────────
        self._settings_nb = _ttk.Notebook(self.settings_overlay)
        self._settings_nb.pack(fill='both', expand=True, padx=10, pady=6)
        self._settings_vars = {}

        # ── Bottom bar ────────────────────────────────────────────
        btn_row = tk.Frame(self.settings_overlay, bg=BG)
        btn_row.pack(fill='x', padx=10, pady=(4, 10))

        self._settings_status = tk.Label(btn_row, text='',
                                          bg=BG, fg=FOR_C,
                                          font=('Helvetica', 11))
        self._settings_status.pack(side='left', padx=10)

        tk.Button(btn_row, text='SAVE & APPLY',
                  bg=ACCENT, fg='#000',
                  font=('Helvetica', 11, 'bold'),
                  relief='flat', cursor='hand2',
                  padx=20, pady=8,
                  command=self._save_settings).pack(side='right', padx=10)

        tk.Button(btn_row, text='+ Add Meeting Type',
                  bg=PANEL, fg=TIMER_C,
                  font=('Helvetica', 10, 'bold'),
                  relief='flat', cursor='hand2',
                  padx=12, pady=8,
                  command=self._add_board_dialog).pack(side='right', padx=(0, 8))

        # Build tabs from current config (includes timer tab at end)
        self._rebuild_settings_tabs()

    def _make_board_tab(self, board_id, color=None):
        """Create a single settings tab for a board. Returns the tab frame."""
        from tkinter import ttk as _ttk
        if color is None:
            colors = [VOTE_C, MOTION_C, TIMER_C, FOR_C, AGAINST_C, ACCENT]
            idx = list(self._settings_vars.keys()).index(board_id) if board_id in self._settings_vars else 0
            color = colors[idx % len(colors)]

        board = self.state_mgr.config.get('boards', {}).get(board_id, {})
        org_name = board.get('org_name', board_id.upper())

        tab = tk.Frame(self._settings_nb, bg=BG)
        self._settings_nb.add(tab, text=f'  {org_name}  ')

        # Delete button for non-default boards
        default_boards = {'council', 'landuse'}
        if board_id not in default_boards:
            del_frame = tk.Frame(tab, bg=BG)
            del_frame.grid(row=0, column=0, columnspan=2, sticky='e', padx=16, pady=(8,0))
            tk.Button(del_frame, text='🗑 Delete this meeting type',
                      bg=BG, fg=AGAINST_C, font=('Helvetica', 9),
                      relief='flat', cursor='hand2',
                      command=lambda bid=board_id: self._delete_board(bid)
                      ).pack(side='right')

        tk.Label(tab, text='Board / Organization Name',
                 bg=BG, fg=SUB, font=('Helvetica', 9), anchor='w').grid(
            row=1, column=0, columnspan=2, sticky='w', padx=16, pady=(10,2))

        org_var = tk.StringVar(value=org_name)
        tk.Entry(tab, textvariable=org_var,
                 bg=PANEL, fg=TEXT, insertbackground=TEXT,
                 font=('Helvetica', 12), relief='flat', bd=0,
                 highlightthickness=1, highlightbackground=color
                 ).grid(row=2, column=0, columnspan=2, sticky='ew',
                        padx=16, pady=(0,10), ipady=6)
        tab.columnconfigure(1, weight=1)

        tk.Label(tab, text='Seat', bg=BG, fg=SUB, font=('Helvetica', 9),
                 width=8, anchor='center').grid(row=3, column=0, padx=(16,4))
        tk.Label(tab, text='Member Name', bg=BG, fg=SUB, font=('Helvetica', 9),
                 anchor='w').grid(row=3, column=1, sticky='w', padx=(4,16))

        members = board.get('members', {})
        seat_vars = {}
        for seat_num in range(1, 6):
            r = seat_num + 3
            tk.Label(tab, text=f'Seat {seat_num}',
                     bg=BG,
                     fg=ACCENT if str(seat_num) == '3' else SUB,
                     font=('Helvetica', 11, 'bold'),
                     width=8, anchor='center').grid(row=r, column=0, padx=(16,4), pady=3)
            existing = members.get(str(seat_num), {}).get('name', f'Seat {seat_num}')
            name_var = tk.StringVar(value=existing)
            tk.Entry(tab, textvariable=name_var,
                     bg=PANEL, fg=TEXT, insertbackground=TEXT,
                     font=('Helvetica', 12), relief='flat', bd=0,
                     highlightthickness=1, highlightbackground=BORDER2
                     ).grid(row=r, column=1, sticky='ew', padx=(4,16), pady=3, ipady=5)
            seat_vars[str(seat_num)] = name_var

        self._settings_vars[board_id] = {'org': org_var, 'seats': seat_vars}
        return tab

    def _build_timer_config_tab(self, tab):
        """Timer settings — default duration and additional time."""
        def fmt_mm_ss(secs):
            return f"{secs // 60}:{secs % 60:02d}"

        def row(parent, r, label, var, hint=''):
            tk.Label(parent, text=label, bg=BG, fg=SUB,
                     font=('Helvetica', 9), anchor='w').grid(
                row=r*2, column=0, columnspan=2, sticky='w', padx=16, pady=(12,2))
            e = tk.Entry(parent, textvariable=var, bg=PANEL, fg=TEXT,
                         insertbackground=TEXT, font=('Helvetica', 13),
                         relief='flat', highlightthickness=1,
                         highlightbackground=TIMER_C, width=10)
            e.grid(row=r*2+1, column=0, sticky='w', padx=16, pady=(0,4), ipady=6)
            if hint:
                tk.Label(parent, text=hint, bg=BG, fg=DIM,
                         font=('Helvetica', 9), anchor='w').grid(
                    row=r*2+1, column=1, sticky='w', padx=(4,16))

        cfg = self.state_mgr.config
        self._timer_default_var = tk.StringVar(
            value=str(cfg.get('timer_default_seconds', 300)))
        self._timer_extra_var   = tk.StringVar(
            value=str(cfg.get('timer_extra_seconds',   120)))

        tab.columnconfigure(1, weight=1)
        row(tab, 0, 'Default Speaking Time (seconds)',
            self._timer_default_var, '300 = 5 min  |  180 = 3 min  |  420 = 7 min')
        row(tab, 1, 'Additional Time Grant (seconds)',
            self._timer_extra_var,   '120 = 2 min  |  60 = 1 min  |  0 = disable')

        tk.Label(tab, text='Changes apply on next timer activation. Also sent to timer keeper LCD via ESPNow.',
                 bg=BG, fg=DIM, font=('Helvetica', 9),
                 justify='left').grid(row=6, column=0, columnspan=2,
                                      sticky='w', padx=16, pady=(16,4))

    def _rebuild_settings_tabs(self):
        """Rebuild all settings tabs from current config."""
        # Clear existing tabs and vars
        for tab_id in self._settings_nb.tabs():
            self._settings_nb.forget(tab_id)
        self._settings_vars = {}

        # Board tabs
        boards = self.state_mgr.config.get('boards', {})
        colors = [VOTE_C, MOTION_C, TIMER_C, FOR_C, AGAINST_C, ACCENT]
        for i, board_id in enumerate(boards):
            self._make_board_tab(board_id, colors[i % len(colors)])

        # Timer config tab always appears last
        timer_tab = tk.Frame(self._settings_nb, bg=BG)
        self._settings_nb.add(timer_tab, text='  ⏱ Timer  ')
        self._build_timer_config_tab(timer_tab)

    def _add_board_dialog(self):
        """Simple dialog to create a new meeting type."""
        dialog = tk.Toplevel(self.settings_overlay)
        dialog.title('Add Meeting Type')
        dialog.configure(bg=BG)
        dialog.geometry('400x280')
        dialog.resizable(False, False)
        dialog.grab_set()  # modal

        tk.Label(dialog, text='New Meeting Type', bg=BG, fg=ACCENT,
                 font=('Helvetica', 14, 'bold')).pack(pady=(20, 4))

        tk.Label(dialog, text='Short ID (no spaces, e.g. planning)',
                 bg=BG, fg=SUB, font=('Helvetica', 9)).pack()
        id_var = tk.StringVar()
        tk.Entry(dialog, textvariable=id_var, bg=PANEL, fg=TEXT,
                 insertbackground=TEXT, font=('Helvetica', 12),
                 relief='flat', highlightthickness=1,
                 highlightbackground=TIMER_C, width=28
                 ).pack(pady=(4, 12), ipady=5)

        tk.Label(dialog, text='Display Name (e.g. Planning Commission)',
                 bg=BG, fg=SUB, font=('Helvetica', 9)).pack()
        name_var = tk.StringVar()
        tk.Entry(dialog, textvariable=name_var, bg=PANEL, fg=TEXT,
                 insertbackground=TEXT, font=('Helvetica', 12),
                 relief='flat', highlightthickness=1,
                 highlightbackground=TIMER_C, width=28
                 ).pack(pady=(4, 12), ipady=5)

        err_lbl = tk.Label(dialog, text='', bg=BG, fg=AGAINST_C,
                           font=('Helvetica', 9))
        err_lbl.pack()

        def do_add():
            bid  = id_var.get().strip().lower().replace(' ', '_')
            bname = name_var.get().strip()
            if not bid:
                err_lbl.config(text='ID cannot be empty'); return
            if not bname:
                err_lbl.config(text='Name cannot be empty'); return
            if bid in self.state_mgr.config.get('boards', {}):
                err_lbl.config(text=f'"{bid}" already exists'); return
            # Add to config
            boards = self.state_mgr.config.get('boards', {})
            boards[bid] = {
                'org_name': bname,
                'members': {str(i): {'seat': i, 'name': f'Seat {i}'} for i in range(1,6)}
            }
            self.state_mgr.handle_action({'type': 'config', 'boards': boards})
            self.cfg['boards'] = boards
            save_cfg(self.cfg)
            # Rebuild tabs so new one appears
            self._rebuild_settings_tabs()
            # Switch to the new tab
            tabs = self._settings_nb.tabs()
            if tabs:
                self._settings_nb.select(tabs[-1])
            self._rebuild_board_buttons()
            dialog.destroy()

        tk.Button(dialog, text='ADD MEETING TYPE',
                  bg=TIMER_C, fg='#000',
                  font=('Helvetica', 11, 'bold'),
                  relief='flat', cursor='hand2',
                  padx=16, pady=8,
                  command=do_add).pack(pady=(8, 4))
        tk.Button(dialog, text='Cancel', bg=BG, fg=SUB,
                  font=('Helvetica', 10), relief='flat', cursor='hand2',
                  command=dialog.destroy).pack()

    def _delete_board(self, board_id):
        """Delete a meeting type (non-default boards only)."""
        import tkinter.messagebox as _mb
        if not _mb.askyesno('Delete Meeting Type',
                             f'Delete "{board_id}"? This cannot be undone.',
                             parent=self.settings_overlay):
            return
        boards = self.state_mgr.config.get('boards', {})
        boards.pop(board_id, None)
        self.state_mgr.handle_action({'type': 'config', 'boards': boards})
        self.cfg['boards'] = boards
        save_cfg(self.cfg)
        self._rebuild_settings_tabs()
        self._rebuild_board_buttons()

    def _show_settings(self):
        """Rebuild tabs from current config and show the settings overlay."""
        self._rebuild_settings_tabs()
        self._settings_status.config(text='')
        self.settings_overlay._center()
        self.settings_overlay.deiconify()
        self.settings_overlay.lift()
        self.settings_overlay.focus_force()

    def _hide_settings(self):
        self.settings_overlay.withdraw()

    def _save_settings(self):
        """Save all board names and member names to state manager via API."""
        boards = {}
        for board_id, vars_dict in self._settings_vars.items():
            org = vars_dict['org'].get().strip() or board_id.upper()
            members = {}
            for seat_str, name_var in vars_dict['seats'].items():
                name = name_var.get().strip() or f'Seat {seat_str}'
                members[seat_str] = {'seat': int(seat_str), 'name': name}
            boards[board_id] = {'org_name': org, 'members': members}

        self.state_mgr.handle_action({'type': 'config', 'boards': boards})
        # Persist to disk
        self.cfg['boards'] = boards
        save_cfg(self.cfg)
        # Save timer config
        try:
            def_s   = int(self._timer_default_var.get().strip())
            extra_s = int(self._timer_extra_var.get().strip())
            self.state_mgr.handle_action({
                'type':                   'config',
                'timer_default_seconds':  def_s,
                'timer_extra_seconds':    extra_s,
                'timer_max_donations':    1 if extra_s > 0 else 0,
            })
            self.cfg['timer_default_seconds'] = def_s
            self.cfg['timer_extra_seconds']   = extra_s
            save_cfg(self.cfg)
            # Push updated config to timer keeper via serial immediately
            self._push_timer_config_to_esp32()
        except ValueError:
            self._settings_status.config(text='⚠  Invalid timer values')
            return

        # Immediately refresh seat card names and header
        for card in self.seat_cards.values():
            card._redraw()
        if self._current_state:
            self._redraw()
        # Rebuild board selector buttons in case org names changed
        self._rebuild_board_buttons()
        self._settings_status.config(text='✓  Saved!')
        self.settings_overlay.after(2000, lambda: self._settings_status.config(text=''))

    def _select_board(self, board_id: str):
        """Select a board and start the meeting."""
        print(f"[BOARD] Selected: {board_id}")
        self._active_board   = board_id
        self._board_selected = True
        self.state_mgr.handle_action({'type': 'config', 'active_board': board_id})
        self.cfg['active_board'] = board_id
        save_cfg(self.cfg)
        # Hide board selector, restore normal layout
        self.board_selector.pack_forget()
        self.header_frame.pack(fill='x', padx=16, pady=(10, 6))
        self.content.pack(fill='both', expand=True, padx=8, pady=(0, 4))
        # Refresh seat card names for the chosen board
        for card in self.seat_cards.values():
            card._redraw()
        # Force redraw
        if self._current_state:
            self._redraw()
        self._build_cog_idle_btn()

    def _return_to_board_selector(self):
        """Return to board selector from an active meeting."""
        # Only allow when in idle mode — not during motion/vote
        st = self._current_state or {}
        if st.get('mode', 'idle') not in ('idle', 'timer'):
            return  # silently ignore during motion/vote
        self._board_selected = False
        self.header_frame.pack_forget()
        self.content.pack_forget()
        if self._timer_win_front:
            self._push_timer_behind()
        self.board_selector.pack(fill='both', expand=True)
        self._rebuild_board_buttons()

    def _build_cog_idle_btn(self):
        """Cog + change-meeting buttons on the status bar when meeting is active."""
        if hasattr(self, '_cog_idle_lbl') and self._cog_idle_lbl.winfo_exists():
            return
        bar = self._status_bar
        # Change meeting button
        self._change_mtg_lbl = tk.Label(bar, text='⇄ Change Meeting',
                 bg='#060709', fg=SUB,
                 cursor='hand2', font=('Helvetica', 10))
        self._change_mtg_lbl.pack(side='right', padx=(0, 12))
        self._change_mtg_lbl.bind('<Button-1>', lambda e: self._return_to_board_selector())
        self._change_mtg_lbl.bind('<Enter>',    lambda e: self._change_mtg_lbl.config(fg=ACCENT))
        self._change_mtg_lbl.bind('<Leave>',    lambda e: self._change_mtg_lbl.config(fg=SUB))
        # Cog settings
        self._cog_idle_lbl = tk.Label(bar, text='⚙',
                 bg='#060709', fg=SUB,
                 cursor='hand2', font=('Helvetica', 10))
        self._cog_idle_lbl.pack(side='right', padx=6)
        self._cog_idle_lbl.bind('<Button-1>', lambda e: self._show_settings())
        self._cog_idle_lbl.bind('<Enter>',    lambda e: self._cog_idle_lbl.config(fg=ACCENT))
        self._cog_idle_lbl.bind('<Leave>',    lambda e: self._cog_idle_lbl.config(fg=SUB))

    # ── BUILD UI ──────────────────────────────────────────────────
    def _build_ui(self):
        self.root = tk.Tk()
        self.root.title(f'Meeting Voting System {VERSION}')
        try:
            self.root.iconbitmap(resource_path('app.ico'))
        except Exception:
            pass
        self.root.configure(bg=BG)

        w = self.cfg.get('win_width', 1366)
        h = self.cfg.get('win_height', 480)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f'{w}x{h}+{(sw-w)//2}+0')
        self.root.resizable(True, True)
        self.root.minsize(800, 320)
        self.root.bind('<Configure>', self._on_resize)

        self._build_header()
        self._build_content()
        self._build_timer_overlay()
        self._build_status_bar()

        self._build_board_selector()
        self._build_settings_overlay()

        # Start on board selector — pack it in place of the normal content
        # header_frame and content were packed by _build_header/_build_content,
        # remove them now and show the selector instead
        self.header_frame.pack_forget()
        self.content.pack_forget()
        # timer_overlay is a Frame — starts unpacked, nothing to remove
        self.board_selector.pack(fill='both', expand=True)
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)
        self.root.after(200, self._start_services)
        self._tick_clock()
        self._tick_blink()
        self.root.mainloop()

    # ── WINDOW MANAGEMENT ────────────────────────────────────────
    def _activate_display(self):
        """
        When vote/motion starts:
        - If 2nd screen exists: open mirror on 2nd screen, leave primary alone
          (PowerPoint stays visible on primary for the operator)
        - If only 1 screen: maximize and take over the primary
        """
        monitors = self._get_all_monitors()
        has_second = len(monitors) > 1

        if has_second:
            # 2nd screen present — just open the mirror, don't touch primary
            print("[WIN] 2nd screen detected — activating mirror only")
            self._open_mirrors()
            return

        # Single screen
        root = self.root
        tx, ty, tw, th_screen = self._get_timer_target_screen()

        try:
            import ctypes, ctypes.wintypes
            current_fg = ctypes.windll.user32.GetForegroundWindow()
            our_hwnd   = ctypes.windll.user32.FindWindowW(None, root.title())
            if current_fg and current_fg != our_hwnd:
                self._prev_hwnd = current_fg
        except Exception:
            our_hwnd = 0

        if self._timer_shown_once:
            # Timer toolbar is (or will be) occupying the top 25% —
            # position voting display in the bottom 75% only
            th_toolbar = th_screen // 4
            below_y    = ty + th_toolbar
            below_h    = th_screen - th_toolbar
            root.state('normal')
            root.geometry(f'{tw}x{below_h}+{tx}+{below_y}')
            print(f"[WIN] Voting display below timer: {tw}x{below_h}+{tx}+{below_y}")
        else:
            # No timer — take full screen
            root.state('zoomed')
            print("[WIN] Voting display fullscreen (no timer)")

        try:
            if our_hwnd:
                ctypes.windll.user32.SetForegroundWindow(our_hwnd)
                ctypes.windll.user32.BringWindowToTop(our_hwnd)
        except Exception as e:
            print(f"[WIN] activate error: {e}")

        root.lift()
        root.focus_force()
        root.attributes('-topmost', True)
        root.after(2000, lambda: root.attributes('-topmost', False))
        self._open_mirrors()

    def _restore_display(self):
        """
        Return the window to its saved size and bring back whatever
        app was in the foreground before we took over.
        """
        # Release topmost immediately so other windows can come forward
        self.root.attributes('-topmost', False)

        # Shrink back to saved size
        self.root.state('normal')
        w  = self.cfg.get('win_width', 1366)
        h  = self.cfg.get('win_height', 480)
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f'{w}x{h}+{(sw-w)//2}+0')

        # Close mirrors on secondary screens
        self._close_mirrors()

        # Restore the window that was in front before we took over
        if self._prev_hwnd:
            try:
                import ctypes
                import ctypes.wintypes

                prev = self._prev_hwnd
                self._prev_hwnd = None

                # Check the window still exists and is not minimized
                if ctypes.windll.user32.IsWindow(prev):
                    SW_RESTORE = 9
                    SW_SHOW    = 5

                    # If minimized, restore it; otherwise just show it
                    is_iconic = ctypes.windll.user32.IsIconic(prev)
                    ctypes.windll.user32.ShowWindow(prev, SW_RESTORE if is_iconic else SW_SHOW)

                    # Allow our process to give focus away
                    ctypes.windll.user32.AllowSetForegroundWindow(
                        ctypes.wintypes.DWORD(-1))   # ASFW_ANY

                    # Bring the previous window to front
                    ctypes.windll.user32.SetForegroundWindow(prev)
                    ctypes.windll.user32.BringWindowToTop(prev)
                    print(f"[WIN] Restored foreground HWND: {prev}")
                else:
                    print("[WIN] Previous window no longer exists — skipping restore")

            except Exception as e:
                print(f"[WIN] restore error: {e}")

    def _get_all_monitors(self):
        """
        Return a list of (x, y, width, height) for every connected monitor.
        Uses the Windows virtual screen API via ctypes.
        Falls back to primary screen only if ctypes unavailable.
        """
        monitors = []
        try:
            import ctypes
            import ctypes.wintypes

            MONITORENUMPROC = ctypes.WINFUNCTYPE(
                ctypes.c_bool,
                ctypes.wintypes.HMONITOR,
                ctypes.wintypes.HDC,
                ctypes.POINTER(ctypes.wintypes.RECT),
                ctypes.wintypes.LPARAM,
            )

            class MONITORINFOEX(ctypes.Structure):
                _fields_ = [
                    ('cbSize',    ctypes.wintypes.DWORD),
                    ('rcMonitor', ctypes.wintypes.RECT),
                    ('rcWork',    ctypes.wintypes.RECT),
                    ('dwFlags',   ctypes.wintypes.DWORD),
                    ('szDevice',  ctypes.c_wchar * 32),
                ]

            def callback(hMonitor, hdcMonitor, lprcMonitor, dwData):
                info = MONITORINFOEX()
                info.cbSize = ctypes.sizeof(MONITORINFOEX)
                ctypes.windll.user32.GetMonitorInfoW(hMonitor, ctypes.byref(info))
                r = info.rcMonitor
                monitors.append((r.left, r.top, r.right - r.left, r.bottom - r.top))
                return True

            ctypes.windll.user32.EnumDisplayMonitors(
                None, None, MONITORENUMPROC(callback), 0)
        except Exception as e:
            print(f"[WIN] monitor enum error: {e}")

        if not monitors:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            monitors = [(0, 0, sw, sh)]

        return monitors

    def _open_mirrors(self):
        """Open a fullscreen mirror window on every monitor except the primary."""
        self._close_mirrors()
        monitors = self._get_all_monitors()
        if len(monitors) <= 1:
            return

        # Primary monitor is the one containing x=0, y=0
        primary_idx = 0
        for i, (x, y, w, h) in enumerate(monitors):
            if x == 0 and y == 0:
                primary_idx = i
                break

        for i, (mx, my, mw, mh) in enumerate(monitors):
            if i == primary_idx:
                continue   # skip primary — main window is already there

            mirror = tk.Toplevel(self.root)
            mirror.configure(bg=BG)
            mirror.overrideredirect(True)   # no title bar, no borders
            mirror.geometry(f'{mw}x{mh}+{mx}+{my}')
            mirror.attributes('-topmost', True)

            # Build a simplified display inside the mirror
            self._build_mirror_content(mirror)
            self._mirror_wins.append(mirror)
            print(f"[MIRROR] Opened on monitor {i}: {mw}x{mh}+{mx}+{my}")

            # Force the mirror to the foreground on the 2nd screen using Win32 API
            # (tkinter attributes('-topmost') alone isn't enough when PowerPoint
            # is fullscreen — we need to actually bring the HWND to front)
            try:
                import ctypes
                mirror.update_idletasks()
                mirror.update()
                mirror_hwnd = ctypes.windll.user32.FindWindowW(None, None)
                # Walk windows to find ours by geometry match
                WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool,
                                                  ctypes.c_size_t, ctypes.c_size_t)
                found_hwnd = [0]
                def find_mirror(hwnd, lp):
                    r = ctypes.wintypes.RECT() if hasattr(ctypes, 'wintypes') else None
                    try:
                        import ctypes.wintypes as wt
                        rr = wt.RECT()
                        ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rr))
                        if (rr.left == mx and rr.top == my and
                            rr.right - rr.left == mw and rr.bottom - rr.top == mh):
                            found_hwnd[0] = hwnd
                            return False
                    except Exception:
                        pass
                    return True
                ctypes.windll.user32.EnumWindows(WNDENUMPROC(find_mirror), 0)
                hwnd = found_hwnd[0]
                if hwnd:
                    ctypes.windll.user32.SetForegroundWindow(hwnd)
                    ctypes.windll.user32.BringWindowToTop(hwnd)
                    SWP_NOMOVE = 0x0002
                    SWP_NOSIZE = 0x0001
                    HWND_TOPMOST = -1
                    ctypes.windll.user32.SetWindowPos(
                        hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                        SWP_NOMOVE | SWP_NOSIZE)
                    print(f"[MIRROR] Forced HWND {hwnd} to foreground on monitor {i}")
            except Exception as e:
                print(f"[MIRROR] foreground error: {e}")

    def _close_mirrors(self):
        for win in self._mirror_wins:
            try: win.destroy()
            except: pass
        self._mirror_wins = []

    def _build_mirror_content(self, mirror):
        """
        Full-resolution mirror of the main display.
        Drawn on a single Canvas using the same layout logic as the main window:
          - Header bar (org name + mode badge) at top ~10%
          - Vote cards top 45% of remaining area
          - Results panel (tally blocks + result banner) bottom 45%
          - Motion and timer modes fill the full content area
        Redraws every 400ms.
        """
        mirror._canvas = tk.Canvas(mirror, bg=BG, highlightthickness=0)
        mirror._canvas.pack(fill='both', expand=True)

        def draw(c, W, H, st):
            c.delete('all')
            mode   = st.get('mode', 'idle')
            votes  = st.get('votes', {})
            timer  = st.get('timer', {})
            motion = st.get('motion', {})
            org    = st.get('org_name', 'VOTING SYSTEM')

            # ── Full background ───────────────────────────────────
            c.create_rectangle(0, 0, W, H, fill=BG, outline='')

            # ── Header bar ────────────────────────────────────────
            hdr_h  = max(48, int(H * 0.10))
            hdr_y  = hdr_h // 2

            # Org name — left-aligned
            org_size = max(16, int(hdr_h * 0.50))
            c.create_text(int(W * 0.04), hdr_y,
                          text=org, fill=ACCENT,
                          font=('Helvetica', org_size, 'bold'),
                          anchor='w')

            # Mode badge — right side
            col      = MODE_COLOR.get(mode, SUB)
            lbl      = MODE_LABEL.get(mode, mode.upper())
            bh       = int(hdr_h * 0.72)
            bw       = max(200, int(W * 0.26))
            bx       = W - bw - int(W * 0.02)
            by       = hdr_y - bh // 2
            badge_bg = blend(BG, col, 0.12) if mode != 'idle' else PANEL
            c.create_rectangle(bx, by, bx+bw, by+bh,
                               fill=badge_bg, outline=col, width=2)
            badge_txt_size = max(11, int(bh * 0.44))
            c.create_text(bx + bw//2, by + bh//2,
                          text=lbl, fill=col,
                          font=('Helvetica', badge_txt_size, 'bold'),
                          anchor='center')

            # Separator below header
            c.create_rectangle(0, hdr_h, W, hdr_h+2, fill=BORDER, outline='')

            # Content area starts below header
            cy0 = hdr_h + 2
            ch  = H - cy0   # total content height

            # ═══════════════════════════════════════════════════
            # TIMER mode — big clock
            # ═══════════════════════════════════════════════════
            if mode == 'timer' and timer.get('active'):
                rem    = timer.get('remaining_seconds', 0)
                total  = max(timer.get('total_seconds', 1), 1)
                pct    = rem / total
                # Color by urgency
                if rem <= 0:      tcol = AGAINST_C
                elif rem <= 10:   tcol = AGAINST_C
                elif rem <= 30:   tcol = MOTION_C
                elif timer.get('running'): tcol = TIMER_C
                else:             tcol = SUB
                speaker = timer.get('speaker_name', '')

                # Red background wash when <=10s or expired
                if rem <= 0:
                    c.create_rectangle(0, cy0, W, cy0+ch,
                                       fill=blend(BG, AGAINST_C, 0.30), outline='')
                elif rem <= 10:
                    intensity = 0.08 + 0.10 * (1.0 - rem / 10.0)
                    c.create_rectangle(0, cy0, W, cy0+ch,
                                       fill=blend(BG, AGAINST_C, intensity), outline='')

                if speaker:
                    sp_size = max(12, int(ch * 0.06))
                    c.create_text(W//2, cy0 + int(ch * 0.12),
                                  text=speaker, fill=TIMER_C,
                                  font=('Helvetica', sp_size, 'bold'),
                                  anchor='center')

                # Scale clock size by urgency
                if rem <= 0:        clk_scale = 0.42
                elif rem <= 10:     clk_scale = 0.38
                elif rem <= 30:     clk_scale = 0.34
                else:               clk_scale = 0.30
                clk_size = max(24, int(ch * clk_scale))
                c.create_text(W//2, cy0 + int(ch * 0.45),
                              text=fmt_time(rem), fill=tcol,
                              font=('Helvetica', clk_size, 'bold'),
                              anchor='center')

                # Progress bar
                bar_x0 = int(W * 0.08); bar_x1 = int(W * 0.92)
                bar_y0 = cy0 + int(ch * 0.78); bar_y1 = bar_y0 + int(ch * 0.05)
                c.create_rectangle(bar_x0, bar_y0, bar_x1, bar_y1,
                                   fill=BORDER, outline='')
                fx = bar_x0 + int((bar_x1-bar_x0) * pct)
                if fx > bar_x0:
                    c.create_rectangle(bar_x0, bar_y0, fx, bar_y1,
                                       fill=tcol, outline='')
                don = timer.get('donations', 0)
                if don:
                    don_size = max(9, int(ch * 0.04))
                    cfg_t    = st.get('timer_config', {})
                    max_don  = cfg_t.get('max_donations', 3)
                    c.create_text(W//2, bar_y1 + int(ch*0.04),
                                  text=f'+{don} donation{"s" if don!=1 else ""} ({max_don-don} remaining)',
                                  fill=SUB, font=('Helvetica', don_size),
                                  anchor='center')
                return

            # ═══════════════════════════════════════════════════
            # MOTION mode — two rows
            # ═══════════════════════════════════════════════════
            if mode == 'motion':
                mover    = motion.get('mover')
                seconder = motion.get('seconder')
                pad_x = int(W * 0.03)
                row_h = int(ch * 0.42)
                gap   = int(ch * 0.04)

                # ── Calculate flag width and role font BEFORE the loop ────────
                import tkinter.font as _tkf2
                # Role font: cap at 48pt so MOTION/SECOND never overflows
                role_size = max(12, min(int(row_h * 0.26), 48))
                try:
                    _rf = _tkf2.Font(family='Helvetica', size=role_size, weight='bold')
                    flag_w = _rf.measure('SECOND') + 32
                except Exception:
                    flag_w = max(100, int(W * 0.13))

                # Name area width — space to the right of the flag
                name_area_w = W - pad_x - flag_w - pad_x - 20

                # Name font: binary-search largest size that fits full name in name_area_w
                def fit_name_size(text, max_w, max_h):
                    lo, hi, best = 10, max_h, 14
                    for _ in range(12):
                        mid = (lo + hi) // 2
                        try:
                            f = _tkf2.Font(family='Helvetica', size=mid, weight='bold')
                            if f.measure(text) <= max_w and mid <= max_h:
                                best = mid; lo = mid + 1
                            else:
                                hi = mid - 1
                        except Exception:
                            break
                    return best

                for idx, (role, data, row_y) in enumerate([
                    ('MOTION', mover,    cy0 + int(ch*0.05)),
                    ('SECOND', seconder, cy0 + int(ch*0.05) + row_h + gap),
                ]):
                    has     = data is not None
                    row_bg  = blend(PANEL, MOTION_C, 0.06) if has else PANEL
                    row_brd = MOTION_C if has else BORDER

                    c.create_rectangle(pad_x, row_y, W-pad_x, row_y+row_h,
                                       fill=row_bg, outline=row_brd, width=2)

                    if role == 'MOTION':
                        c.create_rectangle(pad_x, row_y, pad_x+flag_w, row_y+row_h,
                                           fill=MOTION_C, outline='')
                        flag_fg = '#000000'
                    else:
                        c.create_rectangle(pad_x, row_y, pad_x+flag_w, row_y+row_h,
                                           fill=PANEL, outline='')
                        c.create_rectangle(pad_x, row_y, pad_x+4, row_y+row_h,
                                           fill=MOTION_C, outline='')
                        flag_fg = MOTION_C
                    c.create_rectangle(pad_x+flag_w, row_y+8,
                                       pad_x+flag_w+2, row_y+row_h-8,
                                       fill=MOTION_C, outline='')
                    c.create_text(pad_x + flag_w//2 + (2 if role != 'MOTION' else 0),
                                  row_y + row_h//2,
                                  text=role, fill=flag_fg,
                                  font=('Helvetica', role_size, 'bold'),
                                  anchor='center')

                    name_cx = pad_x + flag_w + name_area_w // 2 + 10
                    if has:
                        dist    = str(data['district'])
                        ab      = self.state_mgr.config.get('active_board', 'council')
                        bds     = self.state_mgr.config.get('boards', {})
                        bm      = bds.get(ab, {}).get('members', {}).get(dist, {})
                        full_nm = bm.get('name', f'Seat {dist}')
                        nm_pts  = full_nm.strip().split(None, 1)
                        nm_first = nm_pts[0] if nm_pts else full_nm
                        nm_last  = nm_pts[1] if len(nm_pts) > 1 else ''
                        # Fit font to name area — cap height too
                        max_h_pt = min(int(row_h * 0.38), 60)
                        ns = fit_name_size(full_nm, name_area_w, max_h_pt)
                        nm_gap = ns + 4
                        nm_y   = row_y + row_h//2 - (nm_gap//2 if nm_last else 0)
                        c.create_text(name_cx, nm_y, text=nm_first,
                                      fill=TEXT,
                                      font=('Helvetica', ns, 'bold'),
                                      anchor='center')
                        if nm_last:
                            c.create_text(name_cx, nm_y + nm_gap, text=nm_last,
                                          fill=TEXT,
                                          font=('Helvetica', ns, 'bold'),
                                          anchor='center')
                    else:
                        wait_size = max(12, min(int(row_h * 0.22), 36))
                        c.create_text(name_cx, row_y + row_h//2,
                                      text=f'Awaiting {role.lower()}…',
                                      fill=DIM,
                                      font=('Helvetica', wait_size, 'italic'),
                                      anchor='center')
                return

            # ═══════════════════════════════════════════════════
            # VOTE / IDLE — Cards top 80%, tally bottom 20%
            # ═══════════════════════════════════════════════════
            cards_h  = int(ch * 0.80)   # top 80%
            tally_y0 = cy0 + cards_h    # bottom 20% starts here
            tally_h  = H - tally_y0

            # ── 5 seat cards ──────────────────────────────────────
            pad      = int(W * 0.012)
            n_cards  = 5
            gap      = int(W * 0.008)
            card_w   = (W - pad*2 - gap*(n_cards-1)) // n_cards

            for i, seat in enumerate(['1','2','3','4','5']):
                vote  = votes.get(seat) if mode == 'vote' else None
                voted = bool(vote)
                vcol  = VOTE_COLOR.get(vote, BORDER2) if voted else BORDER2
                cbg   = blend(PANEL, vcol, 0.10) if voted else PANEL
                cbw   = 3 if voted else 1

                cx0 = pad + i*(card_w+gap)
                cy1 = cy0 + cards_h - 4
                ccx = cx0 + card_w//2

                # Card rectangle
                c.create_rectangle(cx0, cy0+4, cx0+card_w, cy1,
                                   fill=cbg, outline=vcol, width=cbw)

                # Top accent bar
                if voted:
                    bar_h = max(6, int(cards_h * 0.06))
                    c.create_rectangle(cx0, cy0+4,
                                       cx0+card_w, cy0+4+bar_h,
                                       fill=vcol, outline='')

                # Vote circle
                cr  = int(min(card_w, cards_h) * 0.28)
                ccy = cy0 + int(cards_h * 0.40)
                if voted:
                    for ri, alpha in [(cr+14,0.05),(cr+8,0.11),(cr+3,0.20)]:
                        gc = blend(BG, vcol, alpha)
                        c.create_oval(ccx-ri, ccy-ri, ccx+ri, ccy+ri,
                                      fill=gc, outline='')
                    c.create_oval(ccx-cr, ccy-cr, ccx+cr, ccy+cr,
                                  fill=vcol, outline='')
                    icon_size = max(10, int(cr * 0.90))
                    c.create_text(ccx, ccy, text=VOTE_ICON.get(vote,''),
                                  fill='white',
                                  font=('Helvetica', icon_size, 'bold'))
                else:
                    c.create_oval(ccx-cr, ccy-cr, ccx+cr, ccy+cr,
                                  fill='', outline=DIM, width=2)

                # Seat label — split first/last, auto-fit font to card width
                active_board  = self.state_mgr.config.get('active_board', 'council')
                boards        = self.state_mgr.config.get('boards', {})
                board_members = boards.get(active_board, {}).get('members', {})
                full_name     = board_members.get(str(seat), {}).get('name', f'Seat {seat}')
                nm_parts      = full_name.strip().split(None, 1)
                nm_first      = nm_parts[0] if nm_parts else full_name
                nm_last       = nm_parts[1] if len(nm_parts) > 1 else ''
                # Fit font so longest part fits within card width minus padding
                try:
                    import tkinter.font as _snf
                    _lo, _hi, seat_size = 7, int(min(card_w, cards_h) * 0.13), 9
                    for _ in range(10):
                        _mid = (_lo + _hi) // 2
                        _sf  = _snf.Font(family='Helvetica', size=_mid, weight='bold')
                        _longest = max(_sf.measure(nm_first), _sf.measure(nm_last) if nm_last else 0)
                        if _longest <= card_w - 8 and _mid <= int(cards_h * 0.13):
                            seat_size = _mid; _lo = _mid + 1
                        else:
                            _hi = _mid - 1
                except Exception:
                    seat_size = max(9, int(card_w * 0.11))
                nm_gap = seat_size + 3
                seat_y = cy0 + int(cards_h * 0.73) if nm_last else cy0 + int(cards_h * 0.76)
                c.create_text(ccx, seat_y, text=nm_first,
                              fill=TEXT if voted else SUB,
                              font=('Helvetica', seat_size, 'bold'))
                if nm_last:
                    c.create_text(ccx, seat_y + nm_gap, text=nm_last,
                                  fill=TEXT if voted else SUB,
                                  font=('Helvetica', seat_size, 'bold'))
                if voted:
                    v_size = max(7, int(seat_size * 0.78))
                    vote_y = seat_y + (nm_gap if nm_last else 0) + seat_size + 3
                    c.create_text(ccx, vote_y, text=vote.upper(), fill=vcol,
                                  font=('Helvetica', v_size, 'bold'))

            # ── Tally results (bottom half) ───────────────────────
            # Only draw in vote mode — in idle just leave it dark
            if mode != 'vote':
                return

            cnt = {'for':0,'against':0,'abstain':0}
            for v in votes.values():
                if v and v in cnt: cnt[v] += 1
            total = sum(cnt.values())

            # 3 blocks only: FOR / AGAINST / ABSTAIN
            # Thin separator
            c.create_rectangle(0, tally_y0, W, tally_y0+2, fill=BORDER2, outline='')
            counts_h = tally_h
            blocks = [
                ('FOR',     cnt['for'],     FOR_C),
                ('AGAINST', cnt['against'], AGAINST_C),
                ('ABSTAIN', cnt['abstain'], ABSTAIN_C),
            ]
            bw_each = W // 3

            for i, (label, count, color) in enumerate(blocks):
                bx0 = i * bw_each
                bx1 = bx0 + bw_each
                bcx = bx0 + bw_each//2
                blk_bg = blend(BG, color, 0.07) if count > 0 else BG
                c.create_rectangle(bx0, tally_y0+2, bx1, tally_y0+counts_h,
                                   fill=blk_bg, outline='')
                if i > 0:
                    c.create_rectangle(bx0, tally_y0+8, bx0+2, tally_y0+counts_h-8,
                                       fill=BORDER2, outline='')
                num_size = max(20, min(int(counts_h * 0.55), int(bw_each * 0.45)))
                c.create_text(bcx, tally_y0 + int(counts_h * 0.40),
                              text=str(count), fill=color,
                              font=('Helvetica', num_size, 'bold'), anchor='center')
                lbl_size = max(10, int(counts_h * 0.14))
                c.create_text(bcx, tally_y0 + int(counts_h * 0.76),
                              text=label, fill=color,
                              font=('Helvetica', lbl_size, 'bold'), anchor='center')

        def update_mirror():
            if not self._current_state:
                mirror.after(400, update_mirror)
                return
            c = mirror._canvas
            W = c.winfo_width()  or mirror.winfo_width()
            H = c.winfo_height() or mirror.winfo_height()
            if W < 10 or H < 10:
                mirror.after(100, update_mirror)
                return
            draw(c, W, H, self._current_state)
            mirror.after(400, update_mirror)

        mirror.after(200, update_mirror)

    # ── HEADER ────────────────────────────────────────────────────
    def _build_header(self):
        hdr = tk.Frame(self.root, bg=BG)
        hdr.pack(fill='x', padx=16, pady=(10, 6))
        self.header_frame = hdr  # stored so board selector can show/hide it

        # Org name
        self.org_lbl = tk.Label(hdr, text='VOTING SYSTEM',
                                 bg=BG, fg=ACCENT,
                                 font=('Helvetica', 30, 'bold'), anchor='w')
        self.org_lbl.pack(side='left')

        # Right side: clock + mode badge
        right = tk.Frame(hdr, bg=BG)
        right.pack(side='right')

        self.clock_lbl = tk.Label(right, text='00:00:00',
                                   bg=BG, fg=DIM,
                                   font=('Helvetica', 20, 'bold'))
        self.clock_lbl.pack(side='right', padx=(20, 0))

        # Mode badge — canvas drawn for glow effect
        self.mode_canvas = tk.Canvas(right, bg=BG, highlightthickness=0,
                                      width=320, height=48)
        self.mode_canvas.pack(side='right', pady=0)
        self._draw_mode_badge('idle')

    def _draw_mode_badge(self, mode):
        c   = self.mode_canvas
        c.delete('all')
        W   = c.winfo_width()  or 320
        H   = c.winfo_height() or 48
        col = MODE_COLOR.get(mode, SUB)
        lbl = MODE_LABEL.get(mode, mode.upper())

        # Background
        bg_fill = blend(BG, col, 0.12) if mode != 'idle' else PANEL
        c.create_rectangle(1, 1, W-1, H-1, fill=bg_fill, outline='')

        # Border
        border_col = col if mode != 'idle' else BORDER
        border_w   = 2  if mode != 'idle' else 1
        c.create_rectangle(1, 1, W-1, H-1,
                           fill='', outline=border_col, width=border_w)

        # Blinking dot
        dot_col = col if (mode != 'idle' and self._blink_on) else DIM
        c.create_oval(14, H//2-5, 24, H//2+5, fill=dot_col, outline='')

        # Label text
        c.create_text(W//2 + 8, H//2,
                      text=lbl, fill=col,
                      font=('Helvetica', 16, 'bold'),
                      anchor='center')

    def _canvas_rounded_rect(self, c, x0, y0, x1, y1, r, **kw):
        c.create_arc(x0, y0, x0+2*r, y0+2*r, start=90,  extent=90, style='pieslice', **kw)
        c.create_arc(x1-2*r, y0, x1, y0+2*r, start=0,   extent=90, style='pieslice', **kw)
        c.create_arc(x0, y1-2*r, x0+2*r, y1, start=180, extent=90, style='pieslice', **kw)
        c.create_arc(x1-2*r, y1-2*r, x1, y1, start=270, extent=90, style='pieslice', **kw)
        c.create_rectangle(x0+r, y0, x1-r, y1, **kw)
        c.create_rectangle(x0, y0+r, x1, y1-r, **kw)

    # ── CONTENT AREA ─────────────────────────────────────────────
    def _build_content(self):
        # Two-row grid: top 80% = cards, bottom 20% = results
        self.content = tk.Frame(self.root, bg=BG)
        self.content.pack(fill='both', expand=True, padx=8, pady=(0, 4))
        self.content.rowconfigure(0, weight=4)   # cards row  — 80%
        self.content.rowconfigure(1, weight=1)   # results row — 20%
        self.content.columnconfigure(0, weight=1)

        # ── Top half: seat cards ──────────────────────────────────
        self.cards_frame = tk.Frame(self.content, bg=BG)
        self.cards_frame.grid(row=0, column=0, sticky='nsew', pady=(0, 4))
        self.cards_frame.columnconfigure(tuple(range(5)), weight=1)
        self.cards_frame.rowconfigure(0, weight=1)

        self.seat_cards = {}
        for i in range(1, 6):
            card = SeatCard(self.cards_frame, i)
            card.grid(row=0, column=i-1, sticky='nsew', padx=5, pady=4)
            # Give each card a closure that looks up its name from active board config
            def make_getter(seat_num):
                def getter():
                    ab = self.state_mgr.config.get('active_board', 'council')
                    boards = self.state_mgr.config.get('boards', {})
                    m = boards.get(ab, {}).get('members', {}).get(str(seat_num), {})
                    return m.get('name', f'SEAT {seat_num}')
                return getter
            card._name_getter = make_getter(i)
            self.seat_cards[str(i)] = card

        # ── Bottom half: results canvas ───────────────────────────
        # Shown only in vote mode — same grid slot, swapped in/out
        self.results_canvas = tk.Canvas(self.content, bg=BG,
                                         highlightthickness=0)
        self.results_canvas.bind('<Configure>', self._redraw_results)
        # Hidden until vote mode activated

        # ── Motion panel (replaces both halves in motion mode) ────
        self.motion_frame = tk.Frame(self.content, bg=BG)
        self._build_motion_panel()

        # Legacy tally_bar reference kept so _update_tally still works
        # Actual tally is drawn on results_canvas instead
        self.tally_bar = tk.Frame(self.content, bg=BG)  # invisible placeholder

    def _build_tally_bar(self):
        pass   # replaced by _redraw_results canvas

    def _build_motion_panel(self):
        for w in self.motion_frame.winfo_children(): w.destroy()
        self.motion_frame.columnconfigure(0, weight=1)
        self.motion_frame.rowconfigure(0, weight=1)
        self.motion_frame.rowconfigure(1, weight=1)

        def slot(row, role, flag_color, flag_bg):
            f = tk.Canvas(self.motion_frame, bg=PANEL,
                          highlightthickness=1, highlightbackground=BORDER)
            f.grid(row=row, column=0, sticky='nsew', pady=(0, 4) if row == 0 else 0)
            f._role      = role
            f._flag_col  = flag_color
            f._flag_bg   = flag_bg
            f._name      = None
            f.bind('<Configure>', lambda e, ff=f: self._redraw_motion_slot(ff))
            return f

        self.mover_slot    = slot(0, 'MOTION', '#000', MOTION_C)
        self.seconder_slot = slot(1, 'SECOND', MOTION_C, PANEL)

    def _redraw_results(self, event=None):
        """4 big number blocks filling the full canvas. No stats, no banner."""
        c = self.results_canvas
        c.delete('all')
        W = c.winfo_width()
        H = c.winfo_height()
        if W < 10 or H < 10:
            return

        votes = {}
        if self._current_state:
            votes = self._current_state.get('votes', {})
        counts = {'for': 0, 'against': 0, 'abstain': 0}
        for v in votes.values():
            if v and v in counts: counts[v] += 1
        total = sum(counts.values())

        c.create_rectangle(0, 0, W, H, fill=BG, outline='')
        c.create_rectangle(0, 0, W, 2, fill=BORDER2, outline='')

        # 3 blocks only: FOR / AGAINST / ABSTAIN — no voted count, no remaining
        blocks = [
            ('FOR',     counts['for'],     FOR_C),
            ('AGAINST', counts['against'], AGAINST_C),
            ('ABSTAIN', counts['abstain'], ABSTAIN_C),
        ]
        block_w = W // 3

        for i, (label, count, color) in enumerate(blocks):
            bx0 = i * block_w
            bx1 = bx0 + block_w
            cx  = bx0 + block_w // 2

            # Subtle background tint when count > 0
            if count > 0:
                c.create_rectangle(bx0, 2, bx1, H, fill=blend(BG, color, 0.08), outline='')

            # Divider
            if i > 0:
                c.create_rectangle(bx0, 8, bx0+2, H-8, fill=BORDER2, outline='')

            # Big number — centered vertically
            num_size = max(24, min(int(H * 0.55), int(block_w * 0.45)))
            c.create_text(cx, int(H * 0.40),
                          text=str(count), fill=color,
                          font=('Helvetica', num_size, 'bold'), anchor='center')

            # Label below number
            lbl_size = max(11, int(H * 0.14))
            c.create_text(cx, int(H * 0.76),
                          text=label, fill=color,
                          font=('Helvetica', lbl_size, 'bold'), anchor='center')

    def _redraw_motion_slot(self, slot):
        slot.delete('all')
        W = slot.winfo_width()
        H = slot.winfo_height()
        if W < 10 or H < 10: return

        has = slot._name is not None

        # Both rows use the same dark panel background — no confusing color swap
        row_bg  = blend(PANEL, MOTION_C, 0.05) if has else PANEL
        row_brd = MOTION_C if has else BORDER
        slot.configure(bg=row_bg, highlightbackground=row_brd)

        # ── Left flag strip — narrow accent bar with role label ───────────────
        import tkinter.font as _tkf
        # Binary-search font size that fits the label height well, capped at 52pt
        flag_text_size = min(max(12, int(H * 0.30)), 52)
        try:
            _mf    = _tkf.Font(family='Helvetica', size=flag_text_size, weight='bold')
            flag_w = _mf.measure('SECOND') + 36
        except Exception:
            flag_w = max(120, int(W * 0.14))

        # Flag strip — solid accent color for MOTION, outlined for SECOND
        if slot._role == 'MOTION':
            slot.create_rectangle(0, 0, flag_w, H, fill=MOTION_C, outline='')
            flag_fg = '#000000'
        else:
            slot.create_rectangle(0, 0, flag_w, H, fill=PANEL, outline='')
            # Left accent border only
            slot.create_rectangle(0, 0, 4, H, fill=MOTION_C, outline='')
            flag_fg = MOTION_C

        # Role label centered in flag strip
        slot.create_text(flag_w // 2 + (2 if slot._role != 'MOTION' else 0),
                         H // 2,
                         text=slot._role,
                         fill=flag_fg,
                         font=('Helvetica', flag_text_size, 'bold'),
                         anchor='center')

        # Thin separator line
        slot.create_rectangle(flag_w, 6, flag_w+2, H-6,
                              fill=MOTION_C if has else BORDER, outline='')

        # ── Right name area ───────────────────────────────────────────────────
        name_area_w = W - flag_w - 20
        name_cx     = flag_w + name_area_w // 2 + 10

        if has:
            parts      = slot._name.strip().split(None, 1)
            first_name = parts[0] if parts else slot._name
            last_name  = parts[1] if len(parts) > 1 else ''
            # Fit font to name area width — cap at 60% of slot height
            max_name_h = min(int(H * 0.60), 72)
            lo, hi, ns = 14, max_name_h, 18
            try:
                for _ in range(12):
                    mid = (lo + hi) // 2
                    f   = _tkf.Font(family='Helvetica', size=mid, weight='bold')
                    # Size to fit full name on one line OR longest part on two lines
                    longest = max(f.measure(first_name),
                                  f.measure(last_name) if last_name else 0)
                    if longest <= name_area_w and mid <= max_name_h:
                        ns = mid; lo = mid + 1
                    else:
                        hi = mid - 1
            except Exception:
                ns = max(18, int(H * 0.28))
            line_gap = ns + 8
            name_y   = H // 2 - (line_gap // 2 if last_name else 0)
            slot.create_text(name_cx, name_y, text=first_name,
                             fill=TEXT,
                             font=('Helvetica', ns, 'bold'), anchor='center')
            if last_name:
                slot.create_text(name_cx, name_y + line_gap, text=last_name,
                                 fill=TEXT,
                                 font=('Helvetica', ns, 'bold'), anchor='center')
        else:
            wait_size = max(14, min(int(H * 0.20), 36))
            slot.create_text(name_cx, H // 2,
                             text=f'Awaiting {slot._role.lower()}…',
                             fill=DIM,
                             font=('Helvetica', wait_size, 'italic'),
                             anchor='center',
                             width=W - flag_w - 20)

    # ── TIMER OVERLAY ─────────────────────────────────────────────
    def _build_timer_overlay(self):
        """Placeholder — actual timer window is built on first activation."""
        self._timer_win          = None
        self.timer_overlay       = None
        self.timer_clock_canvas  = None
        self.timer_speaker_lbl   = None
        self.timer_don_lbl       = None
        self.timer_pb            = None
        self.timer_pb_bar        = None
        self._timer_clock_text   = '3:00'
        self._timer_clock_color  = TIMER_C
        self._timer_win_front    = False

    def _ensure_timer_win(self):
        """Build the timer Toplevel on first call. Returns True if ready."""
        if self._timer_win is not None:
            return True

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        th = sh // 4

        win = tk.Toplevel(self.root)
        win.title('Timer')
        win.configure(bg=BG)
        win.resizable(False, False)
        win.overrideredirect(True)   # no title bar — docked toolbar look
        # Withdraw immediately so OS never gets a chance to center or snap it
        win.withdraw()
        win.update_idletasks()

        # Clock canvas
        self.timer_clock_canvas = tk.Canvas(win, bg=BG, highlightthickness=0)
        self.timer_clock_canvas.pack(fill='both', expand=True)
        self.timer_clock_canvas.bind('<Configure>', self._redraw_timer_clock)

        # Progress bar
        self.timer_pb = tk.Canvas(win, bg=BORDER2, height=22, highlightthickness=0)
        self.timer_pb.pack(fill='x', side='bottom')
        self.timer_pb_bar = self.timer_pb.create_rectangle(0, 0, 0, 22,
                                                            fill=TIMER_C, outline='')
        self.timer_pb.bind('<Configure>', lambda e: self._update_timer_pb())

        # Dummy labels so _show_timer() doesn't crash
        self.timer_speaker_lbl = tk.Label(win, text='', bg=BG)
        self.timer_don_lbl     = tk.Label(win, text='', bg=BG)

        self._timer_win    = win
        self.timer_overlay = win

        # Number keys → show timer
        for key in list('0123456789'):
            self.root.bind(key, lambda e: self._bring_timer_front())

        win.withdraw()
        return True

    # ── Timer toolbar helpers ─────────────────────────────────────
    def _get_timer_target_screen(self):
        """Return (x, y, w, h) of the screen the timer toolbar should appear on."""
        monitors = self._get_all_monitors()
        primary_idx = 0
        for i, (x, y, w, h) in enumerate(monitors):
            if x == 0 and y == 0:
                primary_idx = i
                break
        if len(monitors) > 1:
            return next(
                (m for i, m in enumerate(monitors) if i != primary_idx),
                monitors[primary_idx]
            )
        return monitors[primary_idx]

    def _find_topmost_window_on_screen(self, sx, sy, sw, sh):
        """Find the topmost visible non-system window whose centre falls on the
        given screen rectangle. Skips our own windows and system UI."""
        try:
            import ctypes, ctypes.wintypes
            user32  = ctypes.windll.user32
            our_hwnd = user32.FindWindowW(None, self.root.title())

            # Collect our own HWNDs to exclude
            own = {our_hwnd}
            if self._timer_win:
                try:
                    own.add(self._timer_win.winfo_id())
                except Exception:
                    pass

            found = []

            EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND,
                                                  ctypes.wintypes.LPARAM)
            # Build set of titles belonging to our own windows to exclude
            own_titles = set()
            for w in [self.root, self._timer_win]:
                try:
                    if w:
                        t = ctypes.create_unicode_buffer(256)
                        user32.GetWindowTextW(w.winfo_id(), t, 256)
                        own_titles.add(t.value)
                except Exception:
                    pass
            # Also exclude by class name — all our windows are TkTopLevel/Tk
            OWN_CLASSES = {'TkTopLevel', 'Tk', 'TkChild'}

            def enum_cb(hwnd, lparam):
                if hwnd in own:
                    return True
                # Skip our own tkinter windows by class name
                cls_buf = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls_buf, 64)
                if cls_buf.value in OWN_CLASSES:
                    return True
                # Skip by title match too
                t_buf = ctypes.create_unicode_buffer(256)
                user32.GetWindowTextW(hwnd, t_buf, 256)
                if t_buf.value in own_titles:
                    return True
                # Must be visible and not minimised
                if not user32.IsWindowVisible(hwnd):
                    return True
                # Skip tool windows / taskbar / desktop
                style   = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
                if style & 0x00000080:   # WS_EX_TOOLWINDOW
                    return True
                # Get window rect
                r = ctypes.wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                ww = r.right  - r.left
                wh = r.bottom - r.top
                if ww < 100 or wh < 100:
                    return True
                # Check centre point is on our target screen
                cx = r.left + ww // 2
                cy = r.top  + wh // 2
                if sx <= cx < sx+sw and sy <= cy < sy+sh:
                    # Get Z-order position (lower index = closer to top)
                    found.append(hwnd)
                return True

            user32.EnumWindows(EnumWindowsProc(enum_cb), 0)

            # EnumWindows returns windows in Z-order top→bottom
            return found[0] if found else None
        except Exception as e:
            print(f"[TIMER] enum error: {e}")
            return None

    def _resize_window_below_timer(self, tx, ty, tw, th_toolbar):
        """Find the topmost window on the target screen and resize it to fill
        the bottom 75%. Uses Win32 EnumWindows + SetWindowPos."""
        try:
            import ctypes, ctypes.wintypes
            user32   = ctypes.windll.user32
            th_screen = th_toolbar * 4
            below_y   = ty + th_toolbar
            below_h   = th_screen - th_toolbar

            hwnd = self._find_topmost_window_on_screen(tx, ty, tw, th_screen)
            if not hwnd:
                print("[TIMER] No window found on target screen to resize")
                return

            # Save original rect
            rect = ctypes.wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            self._timer_pushed_hwnd = hwnd
            self._timer_pushed_rect = (rect.left, rect.top,
                                       rect.right  - rect.left,
                                       rect.bottom - rect.top)

            # Check if maximized
            class WINDOWPLACEMENT(ctypes.Structure):
                _fields_ = [('length',           ctypes.wintypes.UINT),
                             ('flags',            ctypes.wintypes.UINT),
                             ('showCmd',          ctypes.wintypes.UINT),
                             ('ptMinPosition',    ctypes.wintypes.POINT),
                             ('ptMaxPosition',    ctypes.wintypes.POINT),
                             ('rcNormalPosition', ctypes.wintypes.RECT)]
            wp = WINDOWPLACEMENT()
            wp.length = ctypes.sizeof(WINDOWPLACEMENT)
            user32.GetWindowPlacement(hwnd, ctypes.byref(wp))
            self._timer_pushed_maximized = (wp.showCmd == 3)

            buf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, buf, 256)
            print(f"[TIMER] Resizing HWND={hwnd} class={buf.value} max={self._timer_pushed_maximized}")

            # Un-maximize first
            if self._timer_pushed_maximized:
                user32.ShowWindow(hwnd, 9)   # SW_RESTORE
                import time; time.sleep(0.15)

            # Resize to bottom 75% — use both SetWindowPos and MoveWindow for compatibility
            SWP_NOZORDER    = 0x0004
            SWP_FRAMECHANGED= 0x0020
            SWP_NOACTIVATE  = 0x0010
            user32.SetWindowPos(hwnd, 0, tx, below_y, tw, below_h,
                                SWP_NOZORDER | SWP_FRAMECHANGED | SWP_NOACTIVATE)
            user32.MoveWindow(hwnd, tx, below_y, tw, below_h, True)
            print(f"[TIMER] Resized to {tx},{below_y} {tw}x{below_h}")

        except Exception as e:
            print(f"[TIMER] resize error: {e}")

    def _restore_window_under_timer(self):
        """Restore the external window that was resized below the timer toolbar."""
        try:
            import ctypes
            hwnd    = getattr(self, '_timer_pushed_hwnd',      None)
            rect    = getattr(self, '_timer_pushed_rect',      None)
            was_max = getattr(self, '_timer_pushed_maximized', False)
            if not hwnd or not rect:
                return
            user32  = ctypes.windll.user32
            x, y, w, h = rect
            print(f"[TIMER] Restoring HWND={hwnd} to {x},{y} {w}x{h} max={was_max}")
            if was_max:
                user32.ShowWindow(hwnd, 3)   # SW_MAXIMIZE
            else:
                user32.MoveWindow(hwnd, x, y, w, h, True)
            self._timer_pushed_hwnd      = None
            self._timer_pushed_rect      = None
            self._timer_pushed_maximized = False
        except Exception as e:
            print(f"[TIMER] restore error: {e}")

    def _bring_timer_front(self):
        """Show timer toolbar at top of target screen.
        Resize whatever window is on that screen to fill the bottom 75%."""
        if not self._ensure_timer_win(): return
        if self._timer_win_front: return

        tx, ty, tw, th_screen = self._get_timer_target_screen()
        th = th_screen // 4

        # Set geometry then show
        self._timer_win.geometry(f'{tw}x{th}+{tx}+{ty}')
        self._timer_win.update_idletasks()
        self._timer_win.deiconify()
        self._timer_win.update_idletasks()

        # overrideredirect windows need Win32 SetWindowPos to stay in place
        try:
            import ctypes
            hwnd = self._timer_win.winfo_id()
            # HWND_TOPMOST=-1, SWP_SHOWWINDOW=0x0040, SWP_FRAMECHANGED=0x0020
            ctypes.windll.user32.SetWindowPos(hwnd, -1, tx, ty, tw, th,
                                              0x0040 | 0x0020)
            print(f"[TIMER] Docked at {tx},{ty} {tw}x{th} HWND={hwnd}")
        except Exception as e:
            print(f"[TIMER] Win32 error: {e}")

        self._timer_win.attributes('-topmost', True)
        self._timer_win_front = True

        if self._current_state:
            timer = self._current_state.get('timer', {})
            self._show_timer(timer, self._current_state.get('timer_config', {}))

        self._timer_win.update()

        # Resize the topmost window on the target screen to fill bottom 75%
        self._timer_win.after(200, lambda: self._resize_window_below_timer(tx, ty, tw, th))

    def _push_timer_behind(self):
        """Hide timer toolbar and restore the window below it."""
        if not self._timer_win: return
        self._timer_win.withdraw()
        self._timer_win.attributes('-topmost', False)
        self._timer_win_front = False
        self._timer_shown_once = False
        self._restore_window_under_timer()

    def _show_timer_win(self):
        """Show timer frame (number key press)."""
        self._bring_timer_front()

    def _hide_timer_win(self):
        """Hide timer toolbar without ending the timer."""
        if self._timer_win:
            self._timer_win.withdraw()
            self._timer_win.attributes('-topmost', False)
            self._timer_win_front = False
            self._restore_window_under_timer()

    def _redraw_timer_clock(self, event=None):
        c = self.timer_clock_canvas
        c.delete('all')
        W = c.winfo_width()  or 600
        H = c.winfo_height() or 300

        rem = self._timer_rem

        # ── Urgency scale ────────────────────────────────────────
        if rem <= 0:
            scale = 0.72
        elif rem <= 10:
            scale = 0.66
        elif rem <= 30:
            scale = 0.60
        else:
            scale = 0.54
        size = min(int(H * scale), int(W * 0.22))

        # ── Background ────────────────────────────────────────────
        if rem <= 0:
            c.create_rectangle(0, 0, W, H, fill=AGAINST_C, outline='')
            c.create_text(W//2, H//2, text=self._timer_clock_text,
                          fill='#ffffff',
                          font=('Helvetica', size, 'bold'), anchor='center')
            return

        if rem <= 10:
            bg_intensity = 0.15 + 0.10 * (1.0 - rem / 10.0)
            c.create_rectangle(0, 0, W, H,
                               fill=blend(BG, AGAINST_C, bg_intensity), outline='')

        # ── Speaker name above clock (small, top of canvas) ───────
        spk = getattr(self, '_timer_speaker_text', '')
        if spk:
            sp_size = max(10, int(H * 0.12))
            c.create_text(W//2, int(H * 0.14),
                          text=spk, fill=TIMER_C,
                          font=('Helvetica', sp_size, 'bold'), anchor='center')

        # ── Clock — centered, with glow ───────────────────────────
        col = self._timer_clock_color
        cy  = H//2 + (int(H * 0.06) if spk else 0)
        if col != SUB:
            for gs, alpha in [(size+28, 0.04), (size+12, 0.10)]:
                glow_bg = blend(BG if rem > 10 else blend(BG, AGAINST_C, 0.15), col, alpha)
                c.create_text(W//2, cy, text=self._timer_clock_text,
                              fill=glow_bg,
                              font=('Helvetica', gs, 'bold'), anchor='center')
        c.create_text(W//2, cy, text=self._timer_clock_text,
                      fill=col,
                      font=('Helvetica', size, 'bold'), anchor='center')

    def _update_timer_pb(self):
        w   = self.timer_pb.winfo_width() or 1
        x1  = int(w * self._timer_pct)
        col = AGAINST_C if self._timer_pct < 0.15 else TIMER_C
        self.timer_pb.coords(self.timer_pb_bar, 0, 0, x1, 14)
        self.timer_pb.itemconfig(self.timer_pb_bar, fill=col)

    # ── STATUS BAR ────────────────────────────────────────────────
    def _build_status_bar(self):
        bar = tk.Frame(self.root, bg='#060709')
        bar.pack(fill='x', side='bottom')
        self._status_bar = bar  # stored for cog button

        self.status_server  = tk.Label(bar, text='● Server', bg='#060709',
                                        fg=AGAINST_C, font=('Helvetica', 8))
        self.status_server.pack(side='left', padx=8, pady=3)

        self.status_serial  = tk.Label(bar, text='● ESP32', bg='#060709',
                                        fg=AGAINST_C, font=('Helvetica', 8))
        self.status_serial.pack(side='left', padx=4)

        self.status_hotspot = tk.Label(bar, text='● Hotspot', bg='#060709',
                                        fg=AGAINST_C, font=('Helvetica', 8))
        self.status_hotspot.pack(side='left', padx=4)
        self.status_hotspot.config(cursor='hand2')
        self.status_hotspot.bind('<Button-1>', lambda e: self._hotspot_click())

        tk.Label(bar, text=f'Meeting Voting System {VERSION} · {AUTHOR}',
                 bg='#060709', fg='#1a2030',
                 font=('Helvetica', 8)).pack(side='right', padx=8)

        # COM port picker (hidden until needed)
        self._port_bar  = tk.Frame(self.root, bg=PANEL)
        tk.Label(self._port_bar, text='Select ESP32 Master COM port:',
                 bg=PANEL, fg=SUB, font=('Helvetica', 10),
                 padx=12, pady=6).pack(side='left')
        self._port_var   = tk.StringVar()
        self._port_combo = ttk.Combobox(self._port_bar,
                                         textvariable=self._port_var,
                                         state='readonly', width=24,
                                         font=('Helvetica', 10))
        self._port_combo.pack(side='left', padx=6)
        tk.Button(self._port_bar, text='Connect',
                  bg=ACCENT, fg='#000', relief='flat', cursor='hand2',
                  font=('Helvetica', 10, 'bold'), padx=12,
                  command=self._manual_connect).pack(side='left')
        self._raw_ports = []

    # ── SERVICES ──────────────────────────────────────────────────
    def _start_services(self):
        threading.Thread(target=self._start_server, daemon=True).start()
        self.hotspot.start()
        self.serial.start()
        threading.Thread(target=self._timer_push_loop, daemon=True).start()

    def _push_timer_config_to_esp32(self):
        """Send timer config (default + extra seconds) to master via serial.
        Master will broadcast to timer keeper so its display reflects new values."""
        try:
            def_s   = self.state_mgr.config.get('timer_default_seconds', 300)
            extra_s = self.state_mgr.config.get('timer_extra_seconds',   120)
            line = (f'{{"type":"timer_config","default_seconds":{def_s},'
                    f'"extra_seconds":{extra_s}}}')
            self.serial.write_line(line)
            print(f"[TIMER] Config pushed to ESP32: {def_s}s default, {extra_s}s extra")
        except Exception as e:
            print(f"[TIMER] Config push error: {e}")

    def _timer_push_loop(self):
        """Push timer state to master ESP32 via serial every 1s.
        Master broadcasts it as ESPNow to timer keeper LCD.
        1s interval is plenty for a human-readable LCD and halves
        broadcast traffic so seat/chair keypresses are never crowded out."""
        import time
        while True:
            time.sleep(1.0)
            try:
                st = self._current_state
                if not st:
                    continue
                timer = st.get('timer', {})
                if not timer.get('active', False):
                    # Timer not active — send a clear state so LCD shows idle
                    line = '{"type":"timer_state","active":false,"remaining":0,'                            '"total":0,"running":false,"donations":0,"speaker":""}'
                else:
                    rem      = int(timer.get('remaining_seconds', 0))
                    total    = int(timer.get('total_seconds', 1) or 1)
                    running  = bool(timer.get('running', False))
                    donations = int(timer.get('donations', 0))
                    speaker  = str(timer.get('speaker_name', '') or '')
                    # Sanitize speaker for JSON
                    speaker  = speaker.replace('"', "'").replace('\\', '')[:15]
                    expired  = rem <= 0
                    line = (f'{{"type":"timer_state","active":true,' 
                            f'"remaining":{rem},"total":{total},' 
                            f'"running":{str(running).lower()},' 
                            f'"expired":{str(expired).lower()},' 
                            f'"donations":{donations},"speaker":"{speaker}"}}')
                self.serial.write_line(line)
            except Exception as e:
                pass  # don't crash the push loop

    def _start_server(self):
        app, socketio = create_server(self.state_mgr, os.path.abspath(DISPLAY_DIR),
                                       admin_file=os.path.join(os.path.dirname(CFG_PATH), 'admin_password.json'))
        self._app_server = app
        self.root.after(0, lambda: self.status_server.config(
            text='● Server :5000', fg=FOR_C))
        app.run_server(host='0.0.0.0', port=5000)

    def _hotspot_click(self):
        from tkinter import messagebox
        from core.hotspot import SSID, PASSWORD, BACKUP_URL
        info = (f"Backup voting\n\nWiFi: {SSID}\nPassword: {PASSWORD}\n"
                f"Open: {BACKUP_URL}\n\n--- Log ---\n{self.hotspot.log_text()}\n\n"
                "Click Yes to retry starting the hotspot.")
        if messagebox.askyesno('Hotspot', info, parent=self.root):
            self.hotspot.start()

    def _on_hotspot_status(self, msg, ok):
        self.root.after(0, lambda: self.status_hotspot.config(
            text=f'● {msg[:22]}', fg=FOR_C if ok else AGAINST_C))

    def _on_serial_connected(self, port):
        self.cfg['com_port'] = port
        save_cfg(self.cfg)
        self.root.after(0, lambda: [
            self.status_serial.config(text=f'● ESP32 ({port})', fg=FOR_C),
            self._port_bar.pack_forget()])

    def _on_serial_disconnected(self):
        self.root.after(0, lambda: self.status_serial.config(
            text='○ ESP32 disconnected', fg=AGAINST_C))

    def _on_port_needed(self, ports):
        port_list = [f"{p}  {desc}" for p, desc in ports] if ports else ['No ports found']
        self.root.after(0, lambda: self._show_port_picker(port_list, ports))

    def _show_port_picker(self, port_list, ports):
        self.status_serial.config(text='⚠ Select COM port', fg=MOTION_C)
        self._port_combo['values'] = port_list
        if port_list: self._port_combo.current(0)
        self._raw_ports = [p for p, _ in ports] if ports else []
        self._port_bar.pack(fill='x', side='bottom',
                             before=self.root.pack_slaves()[-1])

    def _manual_connect(self):
        idx = self._port_combo.current()
        if idx >= 0 and idx < len(self._raw_ports):
            self.serial.select_port(self._raw_ports[idx])

    # ── SERIAL → STATE ────────────────────────────────────────────
    def _on_serial_message(self, msg: dict):
        t      = msg.get('type', '')
        seat   = msg.get('seat', 0)
        mac    = msg.get('mac', '')

        # ── Register / heartbeat the device on every message ──────
        # ESPNow devices only send a "device" packet on first contact.
        # Subsequent vote/chair/timer packets must also keep the device
        # alive in the registry, otherwise it goes offline after 15s.
        if self._app_server:
            # Build a stable device_id from MAC if available, else seat
            if mac:
                device_id = mac
            elif t in ('vote', 'chair'):
                device_id = f"espnow-seat{seat}"
            elif t == 'timer':
                device_id = 'espnow-timer'
            else:
                device_id = None

            if device_id:
                dtype = ('chair' if t == 'chair' or (t == 'vote' and str(seat) == '3')
                         else 'timer' if t == 'timer'
                         else 'seat')
                action = msg.get('action', '') if t in ('vote','chair','timer') else ''
                self._app_server.register_device(
                    device_id = device_id,
                    dtype     = dtype,
                    seat      = seat,
                    ip        = 'ESPNow',
                    firmware  = 'v2.0',
                    action    = action or None,
                )

        # ── Route action to state manager ─────────────────────────
        if t == 'vote':
            self.state_mgr.handle_action({
                'type': 'vote', 'seat': str(seat),
                'action': msg.get('action', '')})
        elif t == 'chair':
            self.state_mgr.handle_action({
                'type': 'secretary', 'action': msg.get('action', '')})
        elif t == 'timer':
            action = msg.get('action', '')
            # Always send the action to state manager
            self.state_mgr.handle_action({
                'type':         'timer',
                'action':       action,
                'multiplier':   msg.get('multiplier', 1),
                'seconds':      msg.get('seconds', 0),
                'speaker_name': msg.get('speaker_name', ''),
            })
            # On activate: show toolbar immediately
            if action == 'activate':
                self._timer_shown_once = True
                self.root.after(0, self._bring_timer_front)
        elif t == 'device' and self._app_server:
            # First-contact packet — already handled above, nothing extra needed
            pass

    # ── STATE UPDATE → REDRAW ─────────────────────────────────────
    def _on_state_update(self, state: dict):
        self._current_state = state
        self.root.after(0, self._redraw)

    def _redraw(self):
        st = self._current_state
        if not st: return

        mode   = st.get('mode', 'idle')
        votes  = st.get('votes', {})
        motion = st.get('motion', {})
        timer  = st.get('timer', {})

        # ── Window management ────────────────────────────────────────
        timer_active = timer.get('active', False)
        mode_changed = (mode != self._prev_mode)

        if mode_changed:
            if mode in ('motion', 'vote'):
                # Make sure main window is visible before activating
                if not self.root.winfo_viewable():
                    self.root.deiconify()
                self.root.after(50, self._activate_display)
            elif mode == 'idle':
                self.root.after(50, self._close_mirrors)
                if not timer_active:
                    self.root.after(50, self._restore_display)

        # Show/hide timer frame
        # Only show when board is selected and timer is active
        board_ready = self._board_selected
        if timer_active and board_ready and not self._timer_win_front:
            self._bring_timer_front()
        elif (not timer_active or not board_ready) and self._timer_win_front:
            self._push_timer_behind()

        self._prev_mode = mode

        self.org_lbl.config(text=st.get('org_name', 'VOTING SYSTEM'))
        self._draw_mode_badge(mode)

        # Update timer content while visible
        if self._timer_win_front:
            self._show_timer(timer, st.get('timer_config', {}))


        # ── Always show main content ──────────────────────────────
        if not self.content.winfo_ismapped():
            self.content.pack(fill='both', expand=True, padx=8, pady=(0, 4))

        if mode == 'motion':
            # Motion mode: hide cards and results, show motion panel full height
            self.cards_frame.grid_remove()
            self.results_canvas.grid_remove()
            self.tally_bar.grid_remove()
            self.motion_frame.grid(row=0, column=0, rowspan=2, sticky='nsew')
            self._update_motion(motion)
        else:
            # Non-motion: remove motion panel
            self.motion_frame.grid_remove()
            # Always show cards in top half
            self.cards_frame.grid(row=0, column=0, sticky='nsew', pady=(0, 4))
            self._update_cards(votes, mode)
            if mode == 'vote':
                # Show results canvas in bottom half
                self.results_canvas.grid(row=1, column=0, sticky='nsew')
                self._update_tally(votes)
            else:
                self.results_canvas.grid_remove()

    def _update_cards(self, votes, mode):
        for seat, card in self.seat_cards.items():
            vote = votes.get(seat) if mode == 'vote' else None
            card.set_state(vote, mode)

    def _update_motion(self, motion):
        def set_slot(slot, data):
            if data:
                # Look up member name from active board config
                district     = str(data['district'])
                active_board = self.state_mgr.config.get('active_board', 'council')
                boards       = self.state_mgr.config.get('boards', {})
                board_members = boards.get(active_board, {}).get('members', {})
                seat_info    = board_members.get(district, {})
                seat_name    = seat_info.get('name', f'Seat {district}')
                slot._name   = seat_name
            else:
                slot._name = None
            self._redraw_motion_slot(slot)

        set_slot(self.mover_slot,    motion.get('mover'))
        set_slot(self.seconder_slot, motion.get('seconder'))

    def _update_tally(self, votes):
        # Just trigger a canvas redraw — _redraw_results reads _current_state directly
        self._redraw_results()

    def _show_timer(self, timer, cfg):
        rem     = timer.get('remaining_seconds', 0)
        total   = timer.get('total_seconds', 1) or 1
        running = timer.get('running', False)

        self._timer_pct  = rem / total
        self._timer_rem  = rem
        self._timer_clock_text = fmt_time(rem)

        # Color by urgency:
        #   expired  → red (handled by background in _redraw_timer_clock)
        #   ≤10s     → red
        #   ≤30s     → orange/motion color
        #   running  → cyan timer color
        #   paused   → dim grey
        if rem <= 0:
            self._timer_clock_color = AGAINST_C
        elif rem <= 10:
            self._timer_clock_color = AGAINST_C
        elif rem <= 30:
            self._timer_clock_color = MOTION_C
        elif running:
            self._timer_clock_color = TIMER_C
        else:
            self._timer_clock_color = SUB

        self._redraw_timer_clock()
        self._update_timer_pb()

        # Store speaker text for clock canvas
        self._timer_speaker_text = timer.get('speaker_name', '') or ''
        if self.timer_speaker_lbl:
            try: self.timer_speaker_lbl.config(text=self._timer_speaker_text)
            except Exception: pass

        # Donation info
        don       = timer.get('donations', 0)
        extra_s   = cfg.get('extra_seconds', self.state_mgr.config.get('timer_extra_seconds', 120))
        if don:
            mins = extra_s // 60; secs = extra_s % 60
            time_str = f"{mins}:{secs:02d}" if secs else f"{mins} min"
            lbl_text = f"+{time_str} additional time granted"
        elif extra_s > 0:
            mins = extra_s // 60; secs = extra_s % 60
            time_str = f"{mins}:{secs:02d}" if secs else f"{mins} min"
            lbl_text = f"Additional time available: +{time_str}"
        else:
            lbl_text = "No additional time available"
        if self.timer_don_lbl:
            self.timer_don_lbl.config(text=lbl_text)

        # Update timer window background color (red wash when expired)
        if self._timer_win:
            if rem <= 0:
                bg = blend(BG, AGAINST_C, 0.25)
            elif rem <= 10:
                bg = blend(BG, AGAINST_C, 0.10)
            else:
                bg = BG
            try:
                self._timer_win.configure(bg=bg)
                for w in self._timer_win.winfo_children():
                    try: w.configure(bg=bg)
                    except Exception: pass
            except Exception: pass

    # ── ANIMATIONS ────────────────────────────────────────────────
    def _tick_clock(self):
        import datetime
        now = datetime.datetime.now()
        self.clock_lbl.config(text=now.strftime('%I:%M:%S %p'))
        self.root.after(1000, self._tick_clock)

    def _tick_blink(self):
        self._blink_on = not self._blink_on
        if self._current_state:
            mode = self._current_state.get('mode', 'idle')
            if mode != 'idle':
                self._draw_mode_badge(mode)
        self.root.after(700, self._tick_blink)

    def _on_resize(self, event):
        if event.widget == self.root:
            self.cfg['win_width']  = event.width
            self.cfg['win_height'] = event.height
            save_cfg(self.cfg)

    def _on_close(self):
        # Save boards and active_board so names persist across restarts
        self.cfg['boards']       = self.state_mgr.config.get('boards', {})
        self.cfg['active_board'] = self.state_mgr.config.get('active_board', 'council')
        save_cfg(self.cfg)
        self._close_mirrors()
        self.hotspot.stop()
        self.serial.stop()
        self.root.destroy()


if __name__ == '__main__':
    DisplayNativeApp()
