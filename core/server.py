"""
Meeting Voting System v2.0
Designed by Johnathan Evans

core/server.py
──────────────
Flask + SocketIO server that wraps the StateManager.
Runs on localhost:5000.
Serves the display HTML files and all API endpoints.
Both Display.exe (embedded) and Control.exe (over WiFi) use these endpoints.
"""

import hashlib
import json
import os
import secrets
import threading
import time
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, redirect
from flask_socketio import SocketIO, emit

VERSION = "v2.0"
AUTHOR  = "Johnathan Evans"

# Device registry — tracks ESP32 devices seen over serial
_devices      = {}
_devices_lock = threading.Lock()
DEVICE_TIMEOUT_S = 15


def create_server(state_manager, display_dir: str, admin_file: str = None):
    """
    Factory — creates and returns (app, socketio).
    state_manager : StateManager instance
    display_dir   : path to the display/ HTML folder
    """
    app      = Flask(__name__, static_folder=display_dir)
    app.config["SECRET_KEY"] = "meeting-v2-secret"
    socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")


    # ── Admin password protection (remote clients only) ────────────
    # Requests from the Display PC itself (loopback) are always trusted.
    # Anyone else (phones/laptops on the hotspot) must log in first.
    admin_path = admin_file or os.path.join(os.getcwd(), "admin_password.json")
    admin_tokens = set()

    def _hash(pw, salt):
        return hashlib.sha256((salt + pw).encode("utf-8")).hexdigest()

    def _load_admin():
        try:
            with open(admin_path) as f:
                return json.load(f)
        except Exception:
            salt = secrets.token_hex(8)
            return {"salt": salt, "hash": _hash("admin", salt)}   # default password: admin

    def _save_admin(d):
        try:
            with open(admin_path, "w") as f:
                json.dump(d, f)
        except Exception as e:
            print(f"[SERVER] Could not save admin password: {e}")

    def _is_admin():
        if request.remote_addr in ("127.0.0.1", "::1"):
            return True
        return request.cookies.get("admin_token") in admin_tokens

    @app.before_request
    def _guard_admin():
        p = request.path
        protected = (p == "/admin" or p == "/admin.html"
                     or (p.startswith("/api/config") and request.method != "GET"))
        if protected and not _is_admin():
            if p.startswith("/api/"):
                return jsonify({"error": "admin login required"}), 401
            return redirect("/backup?admin=1")

    @app.route("/api/admin/login", methods=["POST"])
    def admin_login():
        pw = (request.json or {}).get("password", "")
        d = _load_admin()
        if secrets.compare_digest(_hash(pw, d["salt"]), d["hash"]):
            tok = secrets.token_hex(16)
            admin_tokens.add(tok)
            resp = jsonify({"status": "ok"})
            resp.set_cookie("admin_token", tok, httponly=True, samesite="Lax")
            return resp
        time.sleep(1)      # slow down guessing
        return jsonify({"error": "Wrong password"}), 403

    @app.route("/api/admin/logout", methods=["POST"])
    def admin_logout():
        admin_tokens.discard(request.cookies.get("admin_token"))
        resp = jsonify({"status": "ok"})
        resp.delete_cookie("admin_token")
        return resp

    @app.route("/api/admin/check", methods=["GET"])
    def admin_check():
        return jsonify({"admin": _is_admin()})

    @app.route("/api/admin/password", methods=["POST"])
    def admin_password():
        if not _is_admin():
            return jsonify({"error": "admin login required"}), 401
        new = (request.json or {}).get("password", "")
        if len(new) < 4:
            return jsonify({"error": "Password must be at least 4 characters"}), 400
        salt = secrets.token_hex(8)
        _save_admin({"salt": salt, "hash": _hash(new, salt)})
        return jsonify({"status": "ok"})

    # ── Captive-portal probes: make phones pop up the backup page ──
    def _portal(*a, **k):
        return redirect("/backup")
    for _path in ("/generate_204", "/gen_204", "/hotspot-detect.html", "/library/test/success.html",
                  "/connecttest.txt", "/ncsi.txt", "/success.txt", "/canonical.html", "/redirect"):
        app.add_url_rule(_path, "portal_" + _path, _portal)

    # ── Push state to all clients whenever StateManager notifies ──
    def on_state_change(state):
        socketio.emit("state_update", state)

    state_manager.add_listener(on_state_change)

    # ── Device helpers ─────────────────────────────────────────────
    def get_devices_list():
        now = time.time()
        with _devices_lock:
            result = []
            for did, d in _devices.items():
                age = now - d["last_seen"]
                result.append({
                    **d,
                    "online":        age < DEVICE_TIMEOUT_S,
                    "last_seen_ago": round(age, 1),
                })
            return sorted(result, key=lambda x: (x["type"], x.get("seat") or 99))

    def register_device(device_id, dtype, seat, ip, firmware="v2.0", action=None):
        now = time.time()
        with _devices_lock:
            existing = _devices.get(device_id, {})
            _devices[device_id] = {
                "device_id":        device_id,
                "type":             dtype,
                "seat":             seat,
                "ip":               ip,
                "firmware":         firmware,
                "last_seen":        now,
                "registered_at":    existing.get("registered_at", datetime.now().isoformat()),
                "last_action":      action or existing.get("last_action", "—"),
                "last_action_time": datetime.now().isoformat() if action else existing.get("last_action_time"),
                "button_log":       existing.get("button_log", []),
            }
            if action:
                log = _devices[device_id]["button_log"]
                log.append({"action": action, "time": datetime.now().isoformat()})
                _devices[device_id]["button_log"] = log[-20:]
        socketio.emit("devices_update", get_devices_list())

    # ── Voting / secretary endpoints ───────────────────────────────
    @app.route("/api/button", methods=["POST"])
    def button_press():
        data   = request.json or {}
        seat   = str(data.get("district") or data.get("seat", ""))
        button = data.get("button", "")
        result = state_manager.handle_action({
            "type": "vote", "seat": seat, "action": button
        })
        return jsonify(result), 200 if "status" in result else 400

    @app.route("/api/secretary/motion", methods=["POST"])
    def secretary_motion():
        r = state_manager.handle_action({"type": "secretary", "action": "motion"})
        return jsonify(r)

    @app.route("/api/secretary/vote", methods=["POST"])
    def secretary_vote():
        r = state_manager.handle_action({"type": "secretary", "action": "vote"})
        return jsonify(r)

    @app.route("/api/secretary/clear", methods=["POST"])
    def secretary_clear():
        r = state_manager.handle_action({"type": "secretary", "action": "clear"})
        return jsonify(r)

    # ── Timer endpoints ────────────────────────────────────────────
    @app.route("/api/timer/activate", methods=["POST"])
    def timer_activate():
        data = request.json or {}
        r = state_manager.handle_action({
            "type": "timer", "action": "activate",
            "multiplier":   data.get("multiplier", 1),
            "speaker_name": data.get("speaker_name", ""),
        })
        return jsonify(r)

    @app.route("/api/timer/start",       methods=["POST"])
    def timer_start():
        return jsonify(state_manager.handle_action({"type": "timer", "action": "start"}))

    @app.route("/api/timer/stop",        methods=["POST"])
    def timer_stop():
        return jsonify(state_manager.handle_action({"type": "timer", "action": "stop"}))

    @app.route("/api/timer/donate",      methods=["POST"])
    def timer_donate():
        return jsonify(state_manager.handle_action({"type": "timer", "action": "donate"}))

    @app.route("/api/timer/end",         methods=["POST"])
    def timer_end():
        return jsonify(state_manager.handle_action({"type": "timer", "action": "end"}))

    @app.route("/api/timer/override", methods=["POST"])
    def timer_override():
        data = request.json or {}
        secs = int(data.get("seconds", 0))
        if secs <= 0:
            return jsonify({"error": "seconds must be > 0"}), 400
        return jsonify(state_manager.handle_action({
            "type": "timer", "action": "override", "seconds": secs
        }))

    @app.route("/api/timer/set_speaker", methods=["POST"])
    def timer_set_speaker():
        data = request.json or {}
        return jsonify(state_manager.handle_action({
            "type": "timer", "action": "set_speaker",
            "speaker_name": data.get("speaker_name", ""),
        }))

    # ── State / config endpoints ───────────────────────────────────
    @app.route("/api/state", methods=["GET"])
    def get_state():
        return jsonify(state_manager.get_state())

    @app.route("/api/config", methods=["GET"])
    def get_config():
        return jsonify(state_manager.config)

    @app.route("/api/config/org", methods=["POST"])
    def update_org():
        data = request.json or {}
        r = state_manager.handle_action({"type": "config", **data})
        return jsonify(r)

    @app.route("/api/config/colors", methods=["POST"])
    def update_colors():
        data = request.json or {}
        r = state_manager.handle_action({"type": "config", "colors": data})
        return jsonify(r)

    @app.route("/api/config/timer", methods=["POST"])
    def update_timer_config():
        data = request.json or {}
        r = state_manager.handle_action({"type": "config", **data})
        return jsonify(r)

    @app.route("/api/config/member", methods=["POST"])
    def update_member():
        data     = request.json or {}
        district = str(data.get("district", ""))
        if district in state_manager.config["members"]:
            if "seat" in data:
                state_manager.config["members"][district]["seat"] = int(data["seat"])
            socketio.emit("state_update", state_manager.get_state())
        return jsonify({"status": "ok"})

    @app.route("/api/config/active_board", methods=["POST"])
    def set_active_board():
        """Switch which board is active (council or landuse)."""
        data  = request.json or {}
        board = data.get("board", "council")
        r = state_manager.handle_action({"type": "config", "active_board": board})
        return jsonify(r)

    @app.route("/api/config/boards", methods=["GET"])
    def get_boards():
        """Return the full boards config."""
        return jsonify({
            "boards":       state_manager.config.get("boards", {}),
            "active_board": state_manager.config.get("active_board", "council"),
        })

    @app.route("/api/config/boards", methods=["POST"])
    def save_boards():
        """Save the full boards config (both board names and all member names)."""
        data = request.json or {}
        r = state_manager.handle_action({"type": "config", "boards": data})
        return jsonify(r)

    @app.route("/api/config/board/<board_id>", methods=["POST"])
    def save_board(board_id):
        """Save a single board's org_name and member names."""
        data = request.json or {}
        r = state_manager.handle_action({
            "type":       "config",
            "board_id":   board_id,
            "board_data": data,
        })
        return jsonify(r)

    # ── Device registry endpoints ──────────────────────────────────
    @app.route("/api/devices", methods=["GET"])
    def api_devices():
        return jsonify(get_devices_list())

    @app.route("/api/devices/register", methods=["POST"])
    def api_device_register():
        data = request.json or {}
        register_device(
            device_id = data.get("device_id", ""),
            dtype     = data.get("type", "unknown"),
            seat      = data.get("seat"),
            ip        = request.remote_addr,
            firmware  = data.get("firmware", "v2.0"),
        )
        return jsonify({"status": "ok"})

    @app.route("/api/devices/heartbeat", methods=["POST"])
    def api_device_heartbeat():
        data = request.json or {}
        did  = data.get("device_id", "")
        with _devices_lock:
            if did in _devices:
                _devices[did]["last_seen"] = time.time()
                _devices[did]["ip"]        = request.remote_addr
        return jsonify({"status": "ok"})

    @app.route("/api/devices/action", methods=["POST"])
    def api_device_action():
        data   = request.json or {}
        did    = data.get("device_id", "")
        action = data.get("action", "")
        with _devices_lock:
            if did in _devices:
                _devices[did]["last_seen"]        = time.time()
                _devices[did]["last_action"]      = action
                _devices[did]["last_action_time"] = datetime.now().isoformat()
                log = _devices[did]["button_log"]
                log.append({"action": action, "time": datetime.now().isoformat()})
                _devices[did]["button_log"] = log[-20:]
        socketio.emit("devices_update", get_devices_list())
        return jsonify({"status": "ok"})

    # ── Static file serving ────────────────────────────────────────
    @app.route("/")
    def serve_display():
        return send_from_directory(display_dir, "display.html")

    @app.route("/admin")
    def serve_admin():
        return send_from_directory(display_dir, "admin.html")

    @app.route("/diagnostic")
    def serve_diagnostic():
        return send_from_directory(display_dir, "diagnostic.html")

    @app.route("/backup")
    def serve_backup():
        return send_from_directory(display_dir, "backup.html")

    @app.route("/tester")
    def serve_tester():
        return send_from_directory(display_dir, "tester.html")

    @app.route("/timer")
    def serve_timer():
        return send_from_directory(display_dir, "timer_keeper.html")

    @app.route("/<path:filename>")
    def serve_static(filename):
        return send_from_directory(display_dir, filename)

    # ── WebSocket ──────────────────────────────────────────────────
    @socketio.on("connect")
    def on_connect():
        emit("state_update",   state_manager.get_state())
        emit("devices_update", get_devices_list())

    # ── UDP Discovery beacon ───────────────────────────────────────
    # Responds to Control.exe auto-discover broadcasts
    DISCOVERY_PORT   = 5001
    DISCOVERY_MAGIC  = b"MEETING_DISCOVER"
    DISCOVERY_PREFIX = "MEETING_SERVER:"

    def _udp_discovery_listener():
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("", DISCOVERY_PORT))
        except OSError as e:
            print(f"[DISCOVERY] Could not bind UDP :{DISCOVERY_PORT} — {e}")
            return
        sock.settimeout(2.0)
        import subprocess as sp
        try:
            out = sp.check_output(["hostname", "-I"], text=True,
                                   stderr=sp.DEVNULL).strip()
            local_ips = [ip for ip in out.split() if not ip.startswith("127.")]
        except Exception:
            local_ips = ["127.0.0.1"]
        print(f"[DISCOVERY] Listening UDP :{DISCOVERY_PORT}  IPs: {local_ips}")
        while True:
            try:
                data, addr = sock.recvfrom(256)
                if data.strip() == DISCOVERY_MAGIC:
                    best = local_ips[0] if local_ips else "127.0.0.1"
                    for ip in local_ips:
                        if ip.rsplit(".", 1)[0] == addr[0].rsplit(".", 1)[0]:
                            best = ip; break
                    reply = f"{DISCOVERY_PREFIX}{best}:5000".encode()
                    sock.sendto(reply, addr)
                    print(f"[DISCOVERY] {addr[0]} → {best}")
            except socket.timeout:
                continue
            except Exception as e:
                print(f"[DISCOVERY] Error: {e}")
                time.sleep(1)

    threading.Thread(target=_udp_discovery_listener, daemon=True).start()

    # Device watchdog — keep diagnostic page live
    def _watchdog():
        while True:
            time.sleep(5)
            socketio.emit("devices_update", get_devices_list())
    threading.Thread(target=_watchdog, daemon=True).start()

    # ── Expose device registration for serial_listener ─────────────
    app.register_device = register_device

    def run(host="0.0.0.0", port=5000):
        print(f"[SERVER] Meeting Voting System {VERSION} — by {AUTHOR}")
        print(f"[SERVER] Listening on {host}:{port}")
        socketio.run(app, host=host, port=port,
                     debug=False, allow_unsafe_werkzeug=True)

    app.run_server = run
    return app, socketio
