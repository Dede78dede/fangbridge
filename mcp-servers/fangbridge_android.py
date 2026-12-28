#!/usr/bin/env python3
"""
FangBridge Phone Control — ADB + KDE Connect + Scrcpy + Syncthing + Bluetooth.
Control Android phone from TUI: screen, SMS, notifications, file share, sync.
"""

import json
import os
import subprocess
import tempfile

DEVICE_ID = None  # Cached KDE Connect device ID


def _cmd(args: list, timeout: int = 15) -> tuple:
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip(), r.stderr.strip(), r.returncode
    except subprocess.TimeoutExpired:
        return "", "Timeout", 1
    except Exception as e:
        return "", str(e)[:200], 1


# ═══ ADB TOOLS ═══
def _adb(cmd: str, timeout: int = 10) -> tuple:
    return _cmd(["adb"] + cmd.split(), timeout)


def _check_device() -> dict:
    out, err, rc = _adb("devices")
    lines = [
        l for l in out.split("\n") if l.strip() and "device" in l and "List" not in l
    ]
    return (
        {"error": "No Android device connected via USB"} if not lines else {"ok": True}
    )


def android_devices() -> dict:
    """List connected devices (ADB + KDE Connect)."""
    adb_out, _, _ = _adb("devices")
    kc_out, _, _ = _cmd(["kdeconnect-cli", "-a", "--id-name-only"], 5)

    adb_devices = [l.split()[0] for l in adb_out.split("\n") if "\tdevice" in l]
    kc_devices = [l.strip() for l in kc_out.split("\n") if l.strip()]

    return {"adb": adb_devices, "kdeconnect": kc_devices}


def android_screen() -> dict:
    """Screenshot via ADB, returns base64 PNG."""
    c = _check_device()
    if "error" in c:
        return c
    out, err, rc = _adb("exec-out screencap -p", 10)
    if rc != 0:
        return {"error": err}
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp.write(out.encode() if isinstance(out, str) else out)
    tmp.close()
    return {
        "saved_to": tmp.name,
        "size_bytes": len(out),
        "note": "Open file to view screenshot",
    }


def android_mirror() -> dict:
    """Launch scrcpy for real-time screen mirroring (opens GUI window)."""
    out, err, rc = _cmd(
        ["scrcpy", "--no-audio", "--window-title", "FangBridge Phone"], 5
    )
    if rc != 0:
        return {"error": err or "scrcpy failed to start"}
    return {
        "status": "scrcpy launched",
        "note": "GUI window opened for real-time control",
    }


def android_tap(x: int, y: int) -> dict:
    c = _check_device()
    if "error" in c:
        return c
    _, err, rc = _adb(f"shell input tap {x} {y}")
    return {"error": err} if rc else {"tapped": [x, y], "ok": True}


def android_swipe(x1: int, y1: int, x2: int, y2: int, ms: int = 300) -> dict:
    c = _check_device()
    if "error" in c:
        return c
    _, err, rc = _adb(f"shell input swipe {x1} {y1} {x2} {y2} {ms}")
    return {"error": err} if rc else {"swiped": f"({x1},{y1})->({x2},{y2})", "ok": True}


def android_type(text: str) -> dict:
    c = _check_device()
    if "error" in c:
        return c
    safe = text.replace(" ", "%s").replace("'", "\\'")
    _, err, rc = _adb(f"shell input text '{safe}'")
    return {"error": err} if rc else {"typed": text[:100], "ok": True}


def android_shell(cmd: str) -> dict:
    """Run a shell command on the Android device via ADB (gated upstream)."""
    out, err, rc = _adb(f"shell {cmd}")
    return {"output": out, "error": err, "rc": rc}


def android_apps(filter_str: str = "") -> dict:
    c = _check_device()
    if "error" in c:
        return c
    cmd = "shell pm list packages" + (f" | grep {filter_str}" if filter_str else "")
    out, _, _ = _adb(cmd, 10)
    pkgs = [
        l.replace("package:", "").strip()
        for l in out.split("\n")
        if l.startswith("package:")
    ]
    return {"packages": pkgs[:50], "count": len(pkgs)}


# ═══ KDE CONNECT TOOLS ═══
def _kc_device() -> str:
    """Get primary KDE Connect device ID, caching it."""
    global DEVICE_ID
    if DEVICE_ID:
        return DEVICE_ID
    out, _, _ = _cmd(["kdeconnect-cli", "-a", "--id-only"], 5)
    ids = [l.strip() for l in out.split("\n") if l.strip()]
    DEVICE_ID = ids[0] if ids else ""
    return DEVICE_ID


def phone_ring() -> dict:
    """Ring the phone via KDE Connect."""
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available. Pair phone first."}
    _, err, rc = _cmd(["kdeconnect-cli", "-d", d, "--ring"], 5)
    return {"error": err} if rc else {"rang": True, "device": d}


def phone_sms(message: str, destination: str) -> dict:
    """Send SMS via KDE Connect."""
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available"}
    _, err, rc = _cmd(
        [
            "kdeconnect-cli",
            "-d",
            d,
            "--send-sms",
            message,
            "--destination",
            destination,
        ],
        10,
    )
    return (
        {"error": err}
        if rc
        else {"sent": True, "to": destination, "message": message[:100]}
    )


def phone_ping(message: str = "") -> dict:
    """Send ping/message to phone."""
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available"}
    args = (
        ["kdeconnect-cli", "-d", d, "--ping-msg", message]
        if message
        else ["kdeconnect-cli", "-d", d, "--ping"]
    )
    _, err, rc = _cmd(args, 5)
    return {"error": err} if rc else {"pinged": True, "message": message}


def phone_share(content: str) -> dict:
    """Share text/URL/file to phone. Auto-detects URL vs file path."""
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available"}
    if content.startswith("http"):
        _, err, rc = _cmd(["kdeconnect-cli", "-d", d, "--share", content], 5)
    elif os.path.exists(content):
        _, err, rc = _cmd(["kdeconnect-cli", "-d", d, "--share", content], 10)
    else:
        _, err, rc = _cmd(["kdeconnect-cli", "-d", d, "--share-text", content], 5)
    return {"error": err} if rc else {"shared": True, "content": content[:100]}


def phone_clipboard() -> dict:
    """Send current clipboard to phone."""
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available"}
    _, err, rc = _cmd(["kdeconnect-cli", "-d", d, "--send-clipboard"], 5)
    return {"error": err} if rc else {"clipboard_sent": True}


def phone_notifications() -> dict:
    """List phone notifications via KDE Connect."""
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available"}
    out, err, rc = _cmd(["kdeconnect-cli", "-d", d, "--list-notifications"], 10)
    if rc:
        return {"error": err}
    notifs = [l.strip() for l in out.split("\n") if l.strip()]
    return {"notifications": notifs[:30], "count": len(notifs)}


def phone_lock() -> dict:
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available"}
    _, err, rc = _cmd(["kdeconnect-cli", "-d", d, "--lock"], 5)
    return {"error": err} if rc else {"locked": True}


def phone_commands() -> dict:
    """List available remote commands on phone (run custom actions)."""
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available"}
    out, _, rc = _cmd(["kdeconnect-cli", "-d", d, "--list-commands"], 5)
    return {"error": "No commands"} if rc else {"commands": out.split("\n")}


def phone_execute(command_id: str) -> dict:
    """Execute a remote command by ID (from phone_commands list)."""
    d = _kc_device()
    if not d:
        return {"error": "No KDE Connect device available"}
    _, err, rc = _cmd(["kdeconnect-cli", "-d", d, "--execute-command", command_id], 5)
    return {"error": err} if rc else {"executed": command_id}


# ═══ BLUETOOTH ═══
def bluetooth_list() -> dict:
    """List Bluetooth devices."""
    out, _, _ = _cmd(["bluetoothctl", "devices"], 5)
    devices = [l.strip() for l in out.split("\n") if "Device" in l]
    return {"devices": devices, "count": len(devices)}


def bluetooth_scan() -> dict:
    """Scan for Bluetooth devices (10s timeout)."""
    _, err, _ = _cmd(["bluetoothctl", "scan", "on"], 3)
    import time

    time.sleep(8)
    out, _, _ = _cmd(["bluetoothctl", "devices"], 3)
    _cmd(["bluetoothctl", "scan", "off"], 3)
    devices = [l.strip() for l in out.split("\n") if "Device" in l]
    return {"scanned": True, "found": devices, "count": len(devices)}


def bluetooth_info(mac: str = "") -> dict:
    """Get info about a Bluetooth device."""
    if not mac:
        out, _, _ = _cmd(["bluetoothctl", "info"], 5)
    else:
        out, _, _ = _cmd(["bluetoothctl", "info", mac], 5)
    return {"info": out.split("\n")}


# ═══ SYNCTHING ═══

def _syncthing_api_key() -> str:
    """Syncthing API key from env or the protected secrets source.

    Process-only: never logged, never returned to the model. Empty
    string means REST is skipped and the CLI fallback is used.
    """
    key = os.environ.get("SYNCTHING_API_KEY", "").strip()
    if key:
        return key
    secrets_file = os.path.expanduser("~/.config/fangbridge/secrets.env")
    try:
        with open(secrets_file, encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("SYNCTHING_API_KEY="):
                    return line.split("=", 1)[1].strip().strip(chr(34)).strip(chr(39))
    except OSError:
        pass
    return ""

def sync_status() -> dict:
    """Check Syncthing status."""
    out, _, rc = _cmd(["syncthing", "cli", "status"], 5)
    if rc:
        return {"error": out or "Syncthing not running"}
    # Try REST API
    try:
        import urllib.request

        req = urllib.request.Request(
            "http://localhost:8384/rest/system/status",
            headers={"X-API-Key": _syncthing_api_key()},
        )
        with urllib.request.urlopen(req, timeout=3) as r:
            return json.loads(r.read())
    except Exception:
        return {"status": "running", "raw": out[:500]}


def sync_folders() -> dict:
    """List synced folders."""
    try:
        import urllib.request

        req = urllib.request.Request(
            "http://localhost:8384/rest/config/folders",
            headers={"X-API-Key": _syncthing_api_key()},
        )
        with urllib.request.urlopen(req, timeout=3) as r:
            folders = json.loads(r.read())
            return {
                "folders": [
                    {
                        "id": f["id"],
                        "path": f["path"],
                        "devices": len(f.get("devices", [])),
                    }
                    for f in folders
                ]
            }
    except Exception:
        out, _, _ = _cmd(["syncthing", "cli", "config", "folders", "list"], 5)
        return {"folders_raw": out[:1000]}


# ═══ PHONE BACKUP ═══
import threading
import time as _time

_backup_status = {"running": False, "bytes": 0, "path": ""}


def phone_backup(path: str = "/sdcard/") -> dict:
    """Copy phone storage to PC via ADB. Runs in background. Monitor with phone_backup_status()."""
    global _backup_status
    if _backup_status["running"]:
        return {"error": "Backup already running", "details": _backup_status}

    ts = _time.strftime("%Y%m%d-%H%M%S")
    dest = os.path.expanduser(f"~/PhoneBackup/{ts}/sdcard/")
    os.makedirs(dest, exist_ok=True)

    def _run():
        global _backup_status
        _backup_status = {"running": True, "bytes": 0, "path": dest}
        subprocess.run(["adb", "pull", path, dest], capture_output=True, timeout=3600)
        _backup_status["running"] = False

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    _time.sleep(0.5)
    return {
        "backup_started": True,
        "source": path,
        "destination": dest,
        "note": "Monitor with phone_backup_status()",
    }


def phone_backup_status() -> dict:
    """Check status of running phone backup."""
    global _backup_status
    if _backup_status["running"] and _backup_status["path"]:
        try:
            import subprocess as _sp

            r = _sp.run(
                ["du", "-sh", _backup_status["path"]],
                capture_output=True,
                text=True,
                timeout=5,
            )
            size = r.stdout.strip().split()[0] if r.stdout.strip() else "?"
            _backup_status["size_so_far"] = size
        except Exception:
            pass
    return _backup_status


# ═══ MCP HANDLER ═══
TOOLS = [
    # ADB (8)
    ("android_devices", "List connected devices: ADB USB + KDE Connect WiFi", {}),
    ("android_screen", "Screenshot phone screen via ADB", {}),
    ("android_mirror", "Launch scrcpy for real-time screen mirroring (GUI window)", {}),
    (
        "android_tap",
        "Tap at coordinates (x,y) on phone screen",
        {"x": "int", "y": "int"},
    ),
    (
        "android_swipe",
        "Swipe from (x1,y1) to (x2,y2)",
        {"x1": "int", "y1": "int", "x2": "int", "y2": "int", "duration_ms": "int"},
    ),
    ("android_type", "Type text on phone", {"text": "str"}),
    ("android_apps", "List installed apps, optional filter", {"package_filter": "str"}),
    ("android_shell", "Run shell command on phone via adb", {"cmd": "str"}),
    # KDE Connect (9)
    ("phone_ring", "Ring the phone via KDE Connect", {}),
    ("phone_sms", "Send SMS via KDE Connect", {"message": "str", "destination": "str"}),
    ("phone_ping", "Send ping/message to phone", {"message": "str"}),
    ("phone_share", "Share text/URL/file to phone", {"content": "str"}),
    ("phone_clipboard", "Send PC clipboard to phone", {}),
    ("phone_notifications", "Read phone notifications via KDE Connect", {}),
    ("phone_lock", "Lock the phone remotely", {}),
    ("phone_commands", "List available remote commands on phone", {}),
    ("phone_execute", "Execute remote command by ID", {"command_id": "str"}),
    # Bluetooth (3)
    ("bluetooth_list", "List paired Bluetooth devices", {}),
    ("bluetooth_scan", "Scan for Bluetooth devices (10s)", {}),
    ("bluetooth_info", "Get Bluetooth device info", {"mac": "str"}),
    # Backup (2)
    (
        "phone_backup",
        "Copy phone storage to PC via ADB. Runs in background.",
        {"path": "str"},
    ),
    ("phone_backup_status", "Check running backup progress (size, status).", {}),
    # Syncthing (2)
    ("sync_status", "Check Syncthing sync status", {}),
    ("sync_folders", "List Syncthing synced folders", {}),
]


def _build_schema(tool):
    name, desc, params = tool
    props = {}
    required = []
    for pname, ptype in params.items():
        props[pname] = {"type": ptype, "description": f"{pname.replace('_', ' ')}"}
        required.append(pname)
    schema = {"type": "object", "properties": props}
    if required:
        schema["required"] = required
    return {"name": name, "description": desc, "inputSchema": schema}


def handle(req: dict) -> dict:
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)

    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {"tools": [_build_schema(t) for t in TOOLS]},
        }

    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})

        try:
            handlers = {
                "android_devices": lambda: android_devices(),
                "android_screen": lambda: android_screen(),
                "android_mirror": lambda: android_mirror(),
                "android_tap": lambda: android_tap(a["x"], a["y"]),
                "android_swipe": lambda: android_swipe(
                    a["x1"], a["y1"], a["x2"], a["y2"], a.get("duration_ms", 300)
                ),
                "android_type": lambda: android_type(a["text"]),
                "android_apps": lambda: android_apps(a.get("package_filter", "")),
                "android_shell": lambda: android_shell(a["cmd"]),
                "phone_ring": lambda: phone_ring(),
                "phone_sms": lambda: phone_sms(a["message"], a["destination"]),
                "phone_ping": lambda: phone_ping(a.get("message", "")),
                "phone_share": lambda: phone_share(a["content"]),
                "phone_clipboard": lambda: phone_clipboard(),
                "phone_notifications": lambda: phone_notifications(),
                "phone_lock": lambda: phone_lock(),
                "phone_commands": lambda: phone_commands(),
                "phone_execute": lambda: phone_execute(a["command_id"]),
                "bluetooth_list": lambda: bluetooth_list(),
                "bluetooth_scan": lambda: bluetooth_scan(),
                "bluetooth_info": lambda: bluetooth_info(a.get("mac", "")),
                "sync_status": lambda: sync_status(),
                "phone_backup": lambda: phone_backup(a.get("path", "/sdcard/")),
                "phone_backup_status": lambda: phone_backup_status(),
                "sync_folders": lambda: sync_folders(),
            }
            r = handlers[t]() if t in handlers else {"error": f"Unknown tool: {t}"}
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(r, ensure_ascii=False, default=str),
                        }
                    ]
                },
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps({"error": str(e)[:200]})}
                    ]
                },
            }

    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
