"""
Meeting Voting System v2.0
Designed by Johnathan Evans

core/state_manager.py
─────────────────────
Central state machine for all voting, motion, and timer logic.
Accepts actions from two sources:
  - serial_listener  (ESP32 master over USB)
  - server           (HTTP from Control.exe over WiFi)
Both paths call the same handle_action() entry point.
Revoting is allowed — any seat can change its vote while vote mode is active.
"""

import threading
import time
from datetime import datetime

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

# ── Default config ────────────────────────────────────────────────
DEFAULT_CONFIG = {
    "org_name":              "VOTING SYSTEM",
    "president_district":    "3",
    "timer_default_seconds": 300,   # 5 minutes
    "timer_extra_seconds":   120,   # 2 minutes additional time (one grant only)
    "timer_max_donations":   1,     # kept for compatibility — only 1 extra grant
    "colors": {
        "for":     "#1fbe5a",
        "against": "#e63b3b",
        "abstain": "#374151",
        "accent":  "#d4a843",
        "motion":  "#f0a000",
        "vote":    "#3a7ef5",
        "timer":   "#22d3ee",
    },
    "members": {
        "1": {"seat": 1},
        "2": {"seat": 2},
        "3": {"seat": 3},
        "4": {"seat": 4},
        "5": {"seat": 5},
    },
    "active_board": "council",
    "boards": {
        "council": {
            "org_name": "CITY COUNCIL",
            "members": {
                "1": {"seat": 1, "name": "Seat 1"},
                "2": {"seat": 2, "name": "Seat 2"},
                "3": {"seat": 3, "name": "Seat 3"},
                "4": {"seat": 4, "name": "Seat 4"},
                "5": {"seat": 5, "name": "Seat 5"},
            }
        },
        "landuse": {
            "org_name": "LAND USE BOARD",
            "members": {
                "1": {"seat": 1, "name": "Seat 1"},
                "2": {"seat": 2, "name": "Seat 2"},
                "3": {"seat": 3, "name": "Seat 3"},
                "4": {"seat": 4, "name": "Seat 4"},
                "5": {"seat": 5, "name": "Seat 5"},
            }
        }
    }
}


class StateManager:
    """
    Thread-safe state machine.
    All mutations go through handle_action().
    Observers register via add_listener() to receive state updates.
    """

    def __init__(self, config: dict = None):
        self._lock      = threading.Lock()
        self.config     = {**DEFAULT_CONFIG, **(config or {})}
        self._listeners = []   # callables notified on every state change
        self._reset_state()

    # ── Internal state ────────────────────────────────────────────
    def _reset_state(self):
        self._mode   = "idle"
        self._motion = {"mover": None, "seconder": None}
        self._votes  = {str(i): None for i in range(1, 6)}
        self._timer  = {
            "active":             False,
            "running":            False,
            "total_seconds":      self.config["timer_default_seconds"],
            "remaining_seconds":  self.config["timer_default_seconds"],
            "donations":          0,
            "speaker_name":       "",
        }
        self._timer_thread    = None
        self._timer_stop      = threading.Event()
        self._last_updated    = None
        self._pending_notify  = False

    # ── Listeners ─────────────────────────────────────────────────
    def add_listener(self, fn):
        """Register a callable(state_dict) called on every state change."""
        self._listeners.append(fn)

    def _notify(self):
        # Just set a flag — actual notification happens after lock is released
        # to avoid deadlock when listeners call get_state() or socketio.emit()
        self._pending_notify = True

    def _fire_notify(self):
        """Fire all listeners. Called OUTSIDE the lock."""
        self._last_updated = datetime.now().isoformat()
        state = self.get_state()
        for fn in self._listeners:
            try:
                fn(state)
            except Exception as e:
                print(f"[STATE] Listener error: {e}")

    # ── Public read ───────────────────────────────────────────────
    def get_state(self) -> dict:
        with self._lock:
            # Use active board's member names if boards are configured
            active_board = self.config.get("active_board", "council")
            boards       = self.config.get("boards", {})
            board        = boards.get(active_board, {})
            board_members = board.get("members", self.config.get("members", {}))
            org_name      = board.get("org_name", self.config.get("org_name", "VOTING SYSTEM"))

            members_by_seat = sorted(
                [{"district": d,
                  "name": m.get("name", f'Seat {m["seat"]}'),
                  **m}
                 for d, m in board_members.items()],
                key=lambda x: x["seat"]
            )
            return {
                "mode":               self._mode,
                "motion":             self._motion,
                "votes":              dict(self._votes),
                "timer":              dict(self._timer),
                "members":            members_by_seat,
                "org_name":           org_name,
                "president_district": self.config.get("president_district", "3"),
                "colors":             self.config.get("colors", DEFAULT_CONFIG["colors"]),
                "active_board":       active_board,
                "boards":             boards,
                "timer_config": {
                    "default_seconds": self.config.get("timer_default_seconds", 300),
                    "extra_seconds":   self.config.get("timer_extra_seconds",   120),
                    "max_donations":   self.config.get("timer_max_donations",   1),
                },
                "timestamp": self._last_updated,
                "version":   VERSION,
                "author":    AUTHOR,
            }

    # ── Main entry point ──────────────────────────────────────────
    def handle_action(self, action: dict) -> dict:
        """
        Process any action from any source.
        action dict keys:
          type    : "vote" | "chair" | "timer" | "secretary" | "config"
          seat    : int (for vote/chair)
          action  : str  (the specific action)
          ...extra keys depending on type
        Returns {"status": "ok"} or {"error": "..."}.
        """
        atype = action.get("type", "")
        act   = action.get("action", "")
        self._pending_notify = False

        with self._lock:
            if atype == "vote":
                result = self._handle_vote(action)
            elif atype in ("chair", "secretary"):
                result = self._handle_secretary(act, action)
            elif atype == "timer":
                result = self._handle_timer(act, action)
            elif atype == "config":
                result = self._handle_config(action)
            else:
                result = {"error": f"Unknown action type: {atype}"}

        # Fire listeners AFTER releasing the lock to avoid deadlock
        if self._pending_notify:
            self._fire_notify()

        return result

    # ── Vote handling ─────────────────────────────────────────────
    def _handle_vote(self, action: dict) -> dict:
        seat   = str(action.get("seat", ""))
        button = action.get("action", "")

        if seat not in self.config["members"]:
            return {"error": f"Unknown seat: {seat}"}
        if button not in ("for", "against", "abstain"):
            return {"error": f"Unknown button: {button}"}

        if self._mode == "vote":
            # Revoting allowed — just overwrite
            self._votes[seat] = button
            self._notify()
            return {"status": "ok", "seat": seat, "vote": button}

        elif self._mode == "motion":
            if button == "for":
                # Any seat including the chair can make or second a motion
                # Get member name from active board config
                active_board  = self.config.get("active_board", "council")
                boards        = self.config.get("boards", {})
                board_members = boards.get(active_board, {}).get("members", {})
                member_name   = board_members.get(seat, {}).get(
                                    "name", f"Seat {seat}")

                if self._motion["mover"] is None:
                    self._motion["mover"] = {
                        "district":  seat,
                        "name":      member_name,
                        "timestamp": datetime.now().isoformat()
                    }
                    self._notify()
                    return {"status": "ok", "role": "mover"}
                elif (self._motion["seconder"] is None and
                      self._motion["mover"]["district"] != seat):
                    self._motion["seconder"] = {
                        "district":  seat,
                        "name":      member_name,
                        "timestamp": datetime.now().isoformat()
                    }
                    self._notify()
                    return {"status": "ok", "role": "seconder"}
                else:
                    return {"status": "ok", "note": "mover and seconder already set"}
            return {"status": "ok", "note": "no action in current mode"}

        return {"status": "ok", "note": "system not in vote or motion mode"}

    # ── Secretary / chair actions ─────────────────────────────────
    def _handle_secretary(self, act: str, action: dict) -> dict:
        if act == "motion":
            # Block if motion or vote already active — only clear button can change it
            if self._mode in ("motion", "vote"):
                return {"status": "blocked",
                        "reason": f"Cannot start motion while in {self._mode} mode"}
            self._mode   = "motion"
            self._motion = {"mover": None, "seconder": None}
            self._votes  = {d: None for d in self._votes}
            self._notify()
            return {"status": "ok", "mode": "motion"}

        elif act == "vote":
            # Block if motion or vote already active
            if self._mode in ("motion", "vote"):
                return {"status": "blocked",
                        "reason": f"Cannot start vote while in {self._mode} mode"}
            self._mode  = "vote"
            self._votes = {d: None for d in self._votes}
            self._notify()
            return {"status": "ok", "mode": "vote"}

        elif act == "clear":
            # Clear motion/vote only — leave timer running independently
            self._mode   = "idle"
            self._motion = {"mover": None, "seconder": None}
            self._votes  = {d: None for d in self._votes}
            self._notify()
            return {"status": "ok", "mode": "idle"}

        return {"error": f"Unknown secretary action: {act}"}

    # ── Timer actions ─────────────────────────────────────────────
    def _handle_timer(self, act: str, action: dict) -> dict:
        default_s  = self.config.get("timer_default_seconds", 180)
        max_don    = self.config.get("timer_max_donations", 3)

        if act == "activate":
            mult  = max(1, min(4, int(action.get("multiplier", 1))))
            total = default_s * mult
            self._stop_timer()
            self._mode = "timer"
            self._timer.update({
                "active":            True,
                "running":           False,
                "total_seconds":     total,
                "remaining_seconds": total,
                "donations":         0,
                "speaker_name":      action.get("speaker_name", ""),
            })
            self._notify()
            return {"status": "ok", "timer": dict(self._timer)}

        elif act == "start":
            if self._mode != "timer":
                return {"error": "Not in timer mode"}
            if not self._timer["running"] and self._timer["remaining_seconds"] > 0:
                self._start_timer_thread()
                self._notify()
            return {"status": "ok"}

        elif act == "donate":
            if self._timer["donations"] >= max_don:
                return {"error": "Max donations reached", "max": max_don}
            self._timer["donations"]         += 1
            self._timer["total_seconds"]     += default_s
            self._timer["remaining_seconds"] += default_s
            self._notify()
            return {"status": "ok", "donations": self._timer["donations"]}

        elif act == "end":
            self._stop_timer()
            self._reset_timer_state()
            # Only return to idle if we're in timer mode.
            # If a motion/vote is active, leave that mode alone.
            if self._mode == "timer":
                self._mode = "idle"
            self._notify()
            return {"status": "ok", "mode": self._mode}

        elif act in ("stop", "pause"):
            # "pause" from keypad, "stop" from HTTP — both pause the timer
            self._stop_timer()
            self._notify()
            return {"status": "ok"}

        elif act == "override":
            # Set timer to exact seconds and activate — no separate activate needed
            secs = int(action.get("seconds", 0))
            if secs <= 0:
                return {"error": "Invalid override seconds"}
            self._stop_timer()
            self._mode = "timer"
            self._timer.update({
                "active":            True,
                "running":           False,
                "total_seconds":     secs,
                "remaining_seconds": secs,
                "donations":         0,
                "speaker_name":      self._timer.get("speaker_name", ""),
            })
            self._notify()
            return {"status": "ok", "seconds": secs, "timer": dict(self._timer)}

        elif act == "set_speaker":
            self._timer["speaker_name"] = action.get("speaker_name", "")
            self._notify()
            return {"status": "ok"}

        return {"error": f"Unknown timer action: {act}"}

    # ── Config actions ────────────────────────────────────────────
    def _handle_config(self, action: dict) -> dict:
        key = action.get("key", "")
        val = action.get("value")
        if key and val is not None:
            self.config[key] = val
            self._notify()
            return {"status": "ok"}
        # Bulk update
        for k in ("org_name", "president_district",
                  "timer_default_seconds", "timer_extra_seconds",
                  "timer_max_donations", "active_board"):
            if k in action:
                self.config[k] = action[k]
        if "colors" in action:
            self.config["colors"].update(action["colors"])
        # Full boards update
        if "boards" in action:
            self.config["boards"] = action["boards"]
        # Update a single board's data
        if "board_id" in action and "board_data" in action:
            bid = action["board_id"]
            if "boards" not in self.config:
                self.config["boards"] = {}
            if bid not in self.config["boards"]:
                self.config["boards"][bid] = {}
            self.config["boards"][bid].update(action["board_data"])
        self._notify()
        return {"status": "ok"}

    # ── Timer thread ──────────────────────────────────────────────
    def _start_timer_thread(self):
        self._timer_stop = threading.Event()
        self._timer["running"] = True
        t = threading.Thread(target=self._timer_tick, daemon=True)
        t.start()
        self._timer_thread = t

    def _stop_timer(self):
        if self._timer_stop:
            self._timer_stop.set()
        self._timer["running"] = False

    def _reset_timer_state(self):
        default_s = self.config.get("timer_default_seconds", 180)
        self._timer = {
            "active":            False,
            "running":           False,
            "total_seconds":     default_s,
            "remaining_seconds": default_s,
            "donations":         0,
            "speaker_name":      "",
        }

    def _timer_tick(self):
        while not self._timer_stop.is_set():
            time.sleep(1)
            should_notify = False
            should_break  = False
            with self._lock:
                if not self._timer["running"]:
                    break
                if self._timer["remaining_seconds"] > 0:
                    self._timer["remaining_seconds"] -= 1
                if self._timer["remaining_seconds"] <= 0:
                    self._timer["running"] = False
                    should_notify = True
                    should_break  = True
                else:
                    should_notify = True
            if should_notify:
                self._fire_notify()
            if should_break:
                break
