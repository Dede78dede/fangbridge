#!/usr/bin/env python3
"""FangBridge Phone Control — ADB + KDE Connect + scrcpy + Syncthing.

Batch C hardening (Fase254): there is no remote-shell tool and no
caller string is ever interpolated into a local or remote shell.
Every external command is a fixed argv list; the only caller values
that reach an argv are validated tokens (device serial/id, package
filter applied in Python, integer coordinates, MAC address, remote
command id, phone destination, allowlisted remote backup path) or
single argv values behind ``--option=value`` (KDE Connect text).
``adb shell`` is used only with fixed subcommands plus validated
integer/allowlisted tokens, because adb joins its arguments for the
device shell: anything that could carry a metacharacter is rejected
before any subprocess runs. Typing is therefore restricted to a
declared safe charset; full text goes through KDE Connect argv.

Syncthing: the API key comes only from the environment or the
protected secrets source (regular file, owner-only mode, owned by
the effective user), is held process-only, is never logged and
never returned to the model. When the key is absent or the source
is not owner-only, REST is skipped (fail-closed) and the declared
CLI fallback is used and reported as such. Fase261: the REST opener
ignores proxy environment and never follows redirects (loopback
only, fixed paths), and no raw CLI output or folder path is ever
returned to the model.

No tool here is live/default: the server stays opt-in (telefono
profile), core-lite is unchanged.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

Result = dict[str, Any]

_MAX_COORD = 10_000
_MAX_SWIPE_MS = 10_000
_MAX_TEXT = 500
_MAX_MESSAGE = 1_000
_MAX_SHARE_TEXT = 2_000
_MAX_SCREENSHOT_BYTES = 20 * 1024 * 1024
_SYNCTHING_ENV = "SYNCTHING_API_KEY"
_SYNCTHING_BASE = "http://127.0.0.1:8384"
_SECRETS_FILE = Path.home() / ".config" / "fangbridge" / "secrets.env"

# Validated-token shapes. None of these can carry a shell
# metacharacter, a leading option dash, a slash or whitespace.
_DEVICE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")
_PACKAGE_FILTER_RE = re.compile(r"^[A-Za-z0-9._-]{0,128}$")
_COMMAND_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_MAC_RE = re.compile(r"^[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}$")
_DESTINATION_RE = re.compile(r"^\+?[0-9][0-9 .()-]{4,19}$")
# Declared safe charset for `input text` (space becomes %s).
_TYPE_RE = re.compile(r"^[A-Za-z0-9 .,_@+\-]{1,500}$")
_REMOTE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+ -]*$")
_REMOTE_ROOTS = ("/sdcard", "/storage/emulated/0")
_SENSITIVE_PARTS = {".ssh", ".gnupg", ".aws"}
_SENSITIVE_NAMES = {"secrets.env", ".env", "credentials", "id_rsa",
                    "id_ed25519"}


def _cmd(argv: list[str], timeout: int = 15) -> tuple[str, str, int]:
    """Run a fixed argv list (never a shell)."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True,
                           timeout=timeout)
        return r.stdout.strip(), r.stderr.strip()[:500], r.returncode
    except subprocess.TimeoutExpired:
        return "", "Timeout", 1
    except OSError as exc:
        return "", type(exc).__name__, 1


def _cmd_bytes(argv: list[str],
               timeout: int = 15) -> tuple[bytes, str, int]:
    try:
        r = subprocess.run(argv, capture_output=True, timeout=timeout)
        return r.stdout, r.stderr.decode("utf-8", "replace")[:500], \
            r.returncode
    except subprocess.TimeoutExpired:
        return b"", "Timeout", 1
    except OSError as exc:
        return b"", type(exc).__name__, 1


def _clean(value: Any, maximum: int) -> str:
    """Strip control characters and clamp untrusted output text."""
    if not isinstance(value, str):
        return ""
    return "".join(c for c in value if c >= " " or c in "\n\t")[:maximum]


def _valid_text(value: Any, maximum: int) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    if len(value) > maximum:
        return None
    if any(ord(c) < 32 and c not in "\n\t" for c in value):
        return None
    return value


def _valid_coord(value: Any, maximum: int = _MAX_COORD) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, str) and value.isdigit():
        value = int(value)
    if not isinstance(value, int) or not 0 <= value <= maximum:
        return None
    return value


# ═══ ADB ═══

def _adb_devices() -> list[tuple[str, str]]:
    out, _, rc = _cmd(["adb", "devices"], 10)
    if rc != 0:
        return []
    devices: list[tuple[str, str]] = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) != 2 or parts[0] == "List":
            continue
        serial, state = parts
        if _DEVICE_RE.fullmatch(serial) and state in (
                "device", "unauthorized", "offline"):
            devices.append((serial, state))
    return devices


def _resolve_adb_device(device: Any = "") -> tuple[str, Result | None]:
    """Validated serial: explicit choice, else the only ready device.

    Multiple ready devices with no explicit choice is ambiguous
    (tap/backup could hit the wrong phone), so it fails closed.
    """
    if device is None:
        device = ""
    if not isinstance(device, str) or (
            device and not _DEVICE_RE.fullmatch(device)):
        return "", {"error": "invalid device"}
    ready = [s for s, state in _adb_devices() if state == "device"]
    if device:
        if device not in ready:
            return "", {"error": "device not connected or not ready"}
        return device, None
    if not ready:
        return "", {"error": "No Android device connected via USB"}
    if len(ready) > 1:
        return "", {"error": "multiple ADB devices: specify device",
                    "devices": ready}
    return ready[0], None


def _adb(serial: str, args: list[str],
         timeout: int = 10) -> tuple[str, str, int]:
    return _cmd(["adb", "-s", serial, *args], timeout)


def android_devices() -> Result:
    """List connected devices (ADB + KDE Connect), ids validated."""
    adb_devices = [s for s, state in _adb_devices() if state == "device"]
    kc_out, _, _ = _cmd(["kdeconnect-cli", "-a", "--id-name-only"], 5)
    kc_devices = []
    for line in kc_out.splitlines():
        cleaned = _clean(line.strip(), 200)
        if cleaned and _DEVICE_RE.fullmatch(cleaned.split()[0]):
            kc_devices.append(cleaned)
    return {"adb": adb_devices, "kdeconnect": kc_devices[:10]}


def android_screen(device: Any = "") -> Result:
    """Screenshot via ADB binary exec-out, saved 0600, PNG checked."""
    serial, error = _resolve_adb_device(device)
    if error:
        return error
    data, err, rc = _adb_bytes(serial)
    if rc != 0 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return {"error": err or "screenshot failed"}
    if len(data) > _MAX_SCREENSHOT_BYTES:
        return {"error": "screenshot too large"}
    directory = Path.home() / ".local" / "state" / "fangbridge" \
        / "screenshots"
    try:
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, name = tempfile.mkstemp(prefix="screen-", suffix=".png",
                                    dir=directory)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.chmod(name, 0o600)
    except OSError as exc:
        return {"error": type(exc).__name__}
    return {"saved_to": name, "size_bytes": len(data),
            "note": "Open file to view screenshot"}


def _adb_bytes(serial: str) -> tuple[bytes, str, int]:
    return _cmd_bytes(
        ["adb", "-s", serial, "exec-out", "screencap", "-p"], 10)


def android_mirror(device: Any = "") -> Result:
    """Launch scrcpy (fixed argv) for the validated serial."""
    serial, error = _resolve_adb_device(device)
    if error:
        return error
    try:
        proc = subprocess.Popen(
            ["scrcpy", "--serial", serial, "--no-audio",
             "--window-title", "FangBridge Phone"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
    except OSError as exc:
        return {"error": type(exc).__name__}
    return {"status": "scrcpy launched", "pid": proc.pid,
            "note": "GUI window opened for real-time control"}


def android_tap(x: Any, y: Any, device: Any = "") -> Result:
    cx, cy = _valid_coord(x), _valid_coord(y)
    if cx is None or cy is None:
        return {"error": "invalid coordinates"}
    serial, error = _resolve_adb_device(device)
    if error:
        return error
    _, err, rc = _adb(serial, ["shell", "input", "tap",
                               str(cx), str(cy)])
    return {"error": err} if rc else {"tapped": [cx, cy], "ok": True}


def android_swipe(x1: Any, y1: Any, x2: Any, y2: Any,
                  ms: Any = 300, device: Any = "") -> Result:
    coords = [_valid_coord(v) for v in (x1, y1, x2, y2)]
    duration = _valid_coord(ms, _MAX_SWIPE_MS)
    if any(c is None for c in coords) or duration is None \
            or duration == 0:
        return {"error": "invalid coordinates or duration"}
    serial, error = _resolve_adb_device(device)
    if error:
        return error
    _, err, rc = _adb(serial, ["shell", "input", "swipe",
                               *[str(c) for c in coords],
                               str(duration)])
    if rc:
        return {"error": err}
    return {"swiped": coords, "duration_ms": duration, "ok": True}


def android_type(text: Any, device: Any = "") -> Result:
    """Type declared-safe text; metacharacters are rejected."""
    if not isinstance(text, str) or not _TYPE_RE.fullmatch(text):
        return {"error": "text outside declared safe charset "
                          "[A-Za-z0-9 .,_@+-], max 500 chars"}
    serial, error = _resolve_adb_device(device)
    if error:
        return error
    encoded = text.replace(" ", "%s")
    _, err, rc = _adb(serial, ["shell", "input", "text", encoded])
    return {"error": err} if rc else {"typed": text[:100], "ok": True}


def android_apps(filter_str: Any = "", device: Any = "") -> Result:
    """List packages; the filter is applied in Python, never in a
    remote pipe."""
    if filter_str is None:
        filter_str = ""
    if not isinstance(filter_str, str) or not _PACKAGE_FILTER_RE \
            .fullmatch(filter_str):
        return {"error": "invalid package filter"}
    serial, error = _resolve_adb_device(device)
    if error:
        return error
    out, err, rc = _adb(serial, ["shell", "pm", "list", "packages"], 10)
    if rc:
        return {"error": err}
    packages = []
    for line in out.splitlines():
        if line.startswith("package:"):
            name = line.removeprefix("package:").strip()
            if _PACKAGE_RE.fullmatch(name) and (
                    not filter_str or filter_str in name):
                packages.append(name)
    return {"packages": packages[:50], "count": len(packages)}


# ═══ KDE CONNECT ═══

def _kc_devices() -> list[str]:
    out, _, rc = _cmd(["kdeconnect-cli", "-a", "--id-only"], 5)
    if rc != 0:
        return []
    return [line.strip() for line in out.splitlines()
            if _DEVICE_RE.fullmatch(line.strip())]


def _resolve_kc_device(device: Any = "") -> tuple[str, Result | None]:
    if device is None:
        device = ""
    if not isinstance(device, str) or (
            device and not _DEVICE_RE.fullmatch(device)):
        return "", {"error": "invalid device"}
    available = _kc_devices()
    if device:
        if device not in available:
            return "", {"error": "KDE Connect device not available"}
        return device, None
    if not available:
        return "", {"error": "No KDE Connect device available. "
                              "Pair phone first."}
    if len(available) > 1:
        return "", {"error": "multiple KDE Connect devices: "
                              "specify device",
                    "devices": available}
    return available[0], None


def _kc(device: str, args: list[str],
        timeout: int = 5) -> tuple[str, str, int]:
    return _cmd(["kdeconnect-cli", f"--device={device}", *args], timeout)


def phone_ring(device: Any = "") -> Result:
    d, error = _resolve_kc_device(device)
    if error:
        return error
    _, err, rc = _kc(d, ["--ring"])
    return {"error": err} if rc else {"rang": True, "device": d}


def phone_sms(message: Any, destination: Any,
              device: Any = "") -> Result:
    text = _valid_text(message, _MAX_MESSAGE)
    if text is None:
        return {"error": "invalid message"}
    if not isinstance(destination, str) or not _DESTINATION_RE \
            .fullmatch(destination):
        return {"error": "invalid destination"}
    d, error = _resolve_kc_device(device)
    if error:
        return error
    _, err, rc = _kc(d, [f"--send-sms={text}",
                         f"--destination={destination}"], 10)
    if rc:
        return {"error": err}
    return {"sent": True, "to": destination, "message": text[:100]}


def phone_ping(message: Any = "", device: Any = "") -> Result:
    if message is None:
        message = ""
    if message != "" and _valid_text(message, _MAX_TEXT) is None:
        return {"error": "invalid message"}
    d, error = _resolve_kc_device(device)
    if error:
        return error
    args = [f"--ping-msg={message}"] if message else ["--ping"]
    _, err, rc = _kc(d, args)
    return {"error": err} if rc else {"pinged": True,
                                       "message": message}


def _share_target(content: str) -> tuple[list[str], Result | None]:
    """Classify share input: http(s) URL, home file, or plain text."""
    if content.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(content)
        if not parsed.netloc or parsed.username or parsed.password \
                or any(c.isspace() or ord(c) < 32 for c in content) \
                or len(content) > 2048:
            return [], {"error": "invalid URL"}
        return [f"--share={content}"], None
    if content.startswith(("/", "~/", "./", "../")):
        path = Path(content).expanduser()
        try:
            resolved = path.resolve(strict=True)
            home = Path.home().resolve()
        except (OSError, RuntimeError):
            return [], {"error": "file not found"}
        if not resolved.is_relative_to(home) or not resolved.is_file():
            return [], {"error": "file outside home or not a file"}
        if _SENSITIVE_PARTS & set(resolved.parts) or \
                resolved.name in _SENSITIVE_NAMES or \
                ".config/fangbridge" in str(resolved):
            return [], {"error": "sensitive file refused"}
        return [f"--share={resolved}"], None
    if _valid_text(content, _MAX_SHARE_TEXT) is None:
        return [], {"error": "invalid share text"}
    return [f"--share-text={content}"], None


def phone_share(content: Any, device: Any = "") -> Result:
    """Share a validated URL, a non-sensitive home file, or text."""
    if not isinstance(content, str) or not content:
        return {"error": "invalid content"}
    args, error = _share_target(content)
    if error:
        return error
    d, error = _resolve_kc_device(device)
    if error:
        return error
    _, err, rc = _kc(d, args, 10)
    return {"error": err} if rc else {"shared": True,
                                       "content": content[:100]}


def phone_clipboard(device: Any = "") -> Result:
    d, error = _resolve_kc_device(device)
    if error:
        return error
    _, err, rc = _kc(d, ["--send-clipboard"])
    return {"error": err} if rc else {"clipboard_sent": True}


def phone_notifications(device: Any = "") -> Result:
    d, error = _resolve_kc_device(device)
    if error:
        return error
    out, err, rc = _kc(d, ["--list-notifications"], 10)
    if rc:
        return {"error": err}
    notifs = [_clean(line.strip(), 300) for line in out.splitlines()
              if line.strip()]
    return {"notifications": notifs[:30], "count": len(notifs)}


def phone_lock(device: Any = "") -> Result:
    d, error = _resolve_kc_device(device)
    if error:
        return error
    _, err, rc = _kc(d, ["--lock"])
    return {"error": err} if rc else {"locked": True}


def phone_commands(device: Any = "") -> Result:
    d, error = _resolve_kc_device(device)
    if error:
        return error
    out, _, rc = _kc(d, ["--list-commands"])
    if rc:
        return {"error": "No commands"}
    lines = [_clean(line, 300) for line in out.splitlines()[:100]]
    return {"commands": lines}


def phone_execute(command_id: Any, device: Any = "") -> Result:
    if not isinstance(command_id, str) or not _COMMAND_ID_RE \
            .fullmatch(command_id):
        return {"error": "invalid command id"}
    d, error = _resolve_kc_device(device)
    if error:
        return error
    _, err, rc = _kc(d, [f"--execute-command={command_id}"])
    return {"error": err} if rc else {"executed": command_id}


# ═══ BLUETOOTH ═══

def bluetooth_list() -> Result:
    out, _, _ = _cmd(["bluetoothctl", "devices"], 5)
    devices = [_clean(line.strip(), 200) for line in out.splitlines()
               if "Device" in line]
    return {"devices": devices[:50], "count": len(devices)}


def bluetooth_scan() -> Result:
    _cmd(["bluetoothctl", "scan", "on"], 3)
    try:
        time.sleep(8)
        out, _, _ = _cmd(["bluetoothctl", "devices"], 3)
    finally:
        _cmd(["bluetoothctl", "scan", "off"], 3)
    devices = [_clean(line.strip(), 200) for line in out.splitlines()
               if "Device" in line]
    return {"scanned": True, "found": devices[:50],
            "count": len(devices)}


def bluetooth_info(mac: Any = "") -> Result:
    if mac is None:
        mac = ""
    if not isinstance(mac, str) or (mac and not _MAC_RE.fullmatch(mac)):
        return {"error": "invalid MAC address"}
    args = ["bluetoothctl", "info", mac.upper()] if mac \
        else ["bluetoothctl", "info"]
    out, err, rc = _cmd(args, 5)
    if rc:
        return {"error": err}
    return {"info": [_clean(line, 300)
                     for line in out.splitlines()[:100]]}


# ═══ SYNCTHING ═══

def _syncthing_api_key() -> str:
    """Key from env or the owner-only secrets source, process-only.

    Fail-closed: a secrets file that is a symlink, not a regular
    file, not owned by the effective user, or readable by group /
    others yields no key, so REST is skipped and the declared CLI
    fallback is used. The value is never logged or returned.
    """
    key = os.environ.get(_SYNCTHING_ENV, "").strip()
    if key:
        return key
    try:
        info = _SECRETS_FILE.lstat()
    except OSError:
        return ""
    if not stat.S_ISREG(info.st_mode) \
            or stat.S_IMODE(info.st_mode) & 0o077 \
            or info.st_uid != os.geteuid() or info.st_size > 1_000_000:
        return ""
    try:
        with _SECRETS_FILE.open(encoding="utf-8") as handle:
            for line in handle:
                name, sep, value = line.partition("=")
                if sep and name.strip() == _SYNCTHING_ENV:
                    return value.strip().strip("\"'")
    except OSError:
        return ""
    return ""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Loopback REST must never follow a redirect off-box."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def,override]
        return None


_SYNCTHING_PATHS = frozenset(
    {"/rest/system/status", "/rest/config/folders"})


def _syncthing_rest(path: str) -> Any | None:
    """Fixed loopback REST GET; None on any failure (no detail).

    Opener without proxy env and without redirects: a stray
    HTTP_PROXY must not route the loopback request (which carries
    the API key header) through an egress proxy, and a 3xx from a
    local impostor must not carry the key off-box.
    """
    if path not in _SYNCTHING_PATHS:
        return None
    key = _syncthing_api_key()
    if not key:
        return None
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect())
    request = urllib.request.Request(
        _SYNCTHING_BASE + path, headers={"X-API-Key": key})
    try:
        with opener.open(request, timeout=3) as response:
            return json.loads(response.read(1_000_000))
    except (OSError, ValueError, urllib.error.URLError):
        return None


def sync_status() -> Result:
    """Syncthing status: REST allowlisted fields, else CLI fallback."""
    _out, _, rc = _cmd(["syncthing", "cli", "status"], 5)
    if rc:
        return {"error": "Syncthing not running"}
    if not _syncthing_api_key():
        # No raw CLI output to the model (Fase261): status only.
        return {"status": "running", "cli_ok": True,
                "rest": "skipped_no_api_key", "fallback": "cli"}
    data = _syncthing_rest("/rest/system/status")
    if not isinstance(data, dict):
        return {"status": "running", "cli_ok": True,
                "rest": "unavailable", "fallback": "cli"}
    allowed = ("uptime", "cpuPercent", "alloc", "sys", "goroutines",
               "startTime", "discoveryEnabled")
    return {"status": "running", "rest": "ok",
            **{k: data[k] for k in allowed if k in data}}


def sync_folders() -> Result:
    """Syncthing folders: REST id/devices only, else CLI fallback.

    No raw CLI output and no local folder paths to the model
    (Fase261); without REST the folder list is declared unavailable
    instead of leaking CLI text.
    """
    if not _syncthing_api_key():
        _out, _, rc = _cmd(
            ["syncthing", "cli", "config", "folders", "list"], 5)
        return {"folders": [], "cli_ok": rc == 0,
                "rest": "skipped_no_api_key", "fallback": "cli"}
    data = _syncthing_rest("/rest/config/folders")
    if not isinstance(data, list):
        _out, _, rc = _cmd(
            ["syncthing", "cli", "config", "folders", "list"], 5)
        return {"folders": [], "cli_ok": rc == 0,
                "rest": "unavailable", "fallback": "cli"}
    folders = []
    for entry in data[:100]:
        if isinstance(entry, dict):
            folders.append({
                "id": _clean(entry.get("id"), 200),
                "devices": len(entry.get("devices", []))
                if isinstance(entry.get("devices"), list) else 0,
                "paused": entry.get("paused") is True,
            })
    return {"folders": folders, "rest": "ok"}


# ═══ PHONE BACKUP ═══
_backup_lock = threading.Lock()
_backup_status: Result = {"running": False, "bytes": 0, "path": ""}


def _valid_remote_path(path: Any) -> str | None:
    """Allowlisted phone path: /sdcard or /storage/emulated/0 only,
    no traversal, no metacharacters, no option-like segments."""
    if not isinstance(path, str) or len(path) > 512 \
            or "\\" in path or "//" in path:
        return None
    candidate = path.rstrip("/") or "/"
    root = next((r for r in _REMOTE_ROOTS
                 if candidate == r or candidate.startswith(r + "/")),
                None)
    if root is None:
        return None
    rest = candidate[len(root):].strip("/")
    if not rest:
        return root + "/"
    segments = rest.split("/")
    if any(not _REMOTE_SEGMENT_RE.fullmatch(s) or s in (".", "..")
           for s in segments):
        return None
    return root + "/" + "/".join(segments)


def phone_backup(path: Any = "/sdcard/", device: Any = "") -> Result:
    """Copy an allowlisted phone path to ~/PhoneBackup/<ts> (0700)."""
    global _backup_status
    remote = _valid_remote_path(path)
    if remote is None:
        return {"error": "invalid remote path: only /sdcard/... or "
                          "/storage/emulated/0/... without traversal"}
    serial, error = _resolve_adb_device(device)
    if error:
        return error
    with _backup_lock:
        if _backup_status["running"]:
            return {"error": "Backup already running",
                    "details": dict(_backup_status)}
        base = Path.home() / "PhoneBackup"
        dest = base / time.strftime("%Y%m%d-%H%M%S")
        try:
            if base.is_symlink():
                return {"error": "backup base is a symlink"}
            dest.mkdir(parents=True, exist_ok=False, mode=0o700)
            if not dest.resolve().is_relative_to(base.resolve()):
                return {"error": "backup destination escapes base"}
        except OSError as exc:
            return {"error": type(exc).__name__}
        _backup_status = {"running": True, "bytes": 0,
                          "path": str(dest), "source": remote}

    def _run() -> None:
        global _backup_status
        _, err, rc = _cmd(["adb", "-s", serial, "pull", remote,
                           str(dest)], 3600)
        with _backup_lock:
            _backup_status = {**_backup_status, "running": False,
                              "rc": rc,
                              "error": err if rc else ""}

    threading.Thread(target=_run, daemon=True).start()
    return {"backup_started": True, "source": remote,
            "destination": str(dest),
            "note": "Monitor with phone_backup_status()"}


def phone_backup_status() -> Result:
    with _backup_lock:
        status = dict(_backup_status)
    path = status.get("path")
    if status.get("running") and isinstance(path, str) and path:
        total = 0
        seen = 0
        for dirpath, _dirs, files in os.walk(path):
            for name in files:
                seen += 1
                if seen > 100_000:
                    break
                try:
                    total += os.path.getsize(
                        os.path.join(dirpath, name))
                except OSError:
                    continue
        status["bytes"] = total
    return status


# ═══ MCP HANDLER ═══
# Param types: "str"/"int" required, "str?"/"int?" optional.
TOOLS: list[tuple[str, str, dict[str, str]]] = [
    # ADB (7; the former remote-shell tool was removed in Fase254)
    ("android_devices", "List connected devices: ADB USB + KDE Connect WiFi", {}),
    ("android_screen", "Screenshot phone screen via ADB", {"device": "str?"}),
    ("android_mirror", "Launch scrcpy for real-time screen mirroring (GUI window)", {"device": "str?"}),
    ("android_tap", "Tap at coordinates (x,y) on phone screen",
     {"x": "int", "y": "int", "device": "str?"}),
    ("android_swipe", "Swipe from (x1,y1) to (x2,y2)",
     {"x1": "int", "y1": "int", "x2": "int", "y2": "int",
      "duration_ms": "int?", "device": "str?"}),
    ("android_type", "Type declared-safe text on phone",
     {"text": "str", "device": "str?"}),
    ("android_apps", "List installed apps, optional package filter",
     {"package_filter": "str?", "device": "str?"}),
    # KDE Connect (9)
    ("phone_ring", "Ring the phone via KDE Connect", {"device": "str?"}),
    ("phone_sms", "Send SMS via KDE Connect",
     {"message": "str", "destination": "str", "device": "str?"}),
    ("phone_ping", "Send ping/message to phone",
     {"message": "str?", "device": "str?"}),
    ("phone_share", "Share validated URL, home file or text to phone",
     {"content": "str", "device": "str?"}),
    ("phone_clipboard", "Send PC clipboard to phone", {"device": "str?"}),
    ("phone_notifications", "Read phone notifications via KDE Connect",
     {"device": "str?"}),
    ("phone_lock", "Lock the phone remotely", {"device": "str?"}),
    ("phone_commands", "List available remote commands on phone",
     {"device": "str?"}),
    ("phone_execute", "Execute remote command by validated ID",
     {"command_id": "str", "device": "str?"}),
    # Bluetooth (3)
    ("bluetooth_list", "List paired Bluetooth devices", {}),
    ("bluetooth_scan", "Scan for Bluetooth devices (10s)", {}),
    ("bluetooth_info", "Get Bluetooth device info", {"mac": "str?"}),
    # Backup (2)
    ("phone_backup", "Copy allowlisted phone path to PC via ADB, background",
     {"path": "str?", "device": "str?"}),
    ("phone_backup_status", "Check running backup progress.", {}),
    # Syncthing (2)
    ("sync_status", "Check Syncthing sync status", {}),
    ("sync_folders", "List Syncthing synced folders", {}),
]


def _build_schema(tool: tuple[str, str, dict[str, str]]) -> Result:
    name, desc, params = tool
    props: dict[str, Any] = {}
    required: list[str] = []
    for pname, ptype in params.items():
        optional = ptype.endswith("?")
        props[pname] = {"type": ptype.rstrip("?"),
                        "description": pname.replace("_", " ")}
        if not optional:
            required.append(pname)
    schema: Result = {"type": "object", "properties": props}
    if required:
        schema["required"] = required
    return {"name": name, "description": desc, "inputSchema": schema}


def handle(req: dict[str, Any]) -> Result:
    method = req.get("method", "")
    params = req.get("params", {})
    if not isinstance(params, dict):
        params = {}
    rid = req.get("id", 1)

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid,
                "result": {"tools": [_build_schema(t) for t in TOOLS]}}

    if method == "tools/call":
        name = params.get("name", "")
        if not isinstance(name, str):
            name = ""
        args = params.get("arguments", {})
        if not isinstance(args, dict):
            args = {}
        device = args.get("device", "")
        handlers: dict[str, Any] = {
            "android_devices": lambda: android_devices(),
            "android_screen": lambda: android_screen(device),
            "android_mirror": lambda: android_mirror(device),
            "android_tap": lambda: android_tap(
                args.get("x"), args.get("y"), device),
            "android_swipe": lambda: android_swipe(
                args.get("x1"), args.get("y1"), args.get("x2"),
                args.get("y2"), args.get("duration_ms", 300), device),
            "android_type": lambda: android_type(
                args.get("text"), device),
            "android_apps": lambda: android_apps(
                args.get("package_filter", ""), device),
            "phone_ring": lambda: phone_ring(device),
            "phone_sms": lambda: phone_sms(
                args.get("message"), args.get("destination"), device),
            "phone_ping": lambda: phone_ping(
                args.get("message", ""), device),
            "phone_share": lambda: phone_share(
                args.get("content"), device),
            "phone_clipboard": lambda: phone_clipboard(device),
            "phone_notifications": lambda: phone_notifications(device),
            "phone_lock": lambda: phone_lock(device),
            "phone_commands": lambda: phone_commands(device),
            "phone_execute": lambda: phone_execute(
                args.get("command_id"), device),
            "bluetooth_list": lambda: bluetooth_list(),
            "bluetooth_scan": lambda: bluetooth_scan(),
            "bluetooth_info": lambda: bluetooth_info(
                args.get("mac", "")),
            "sync_status": lambda: sync_status(),
            "phone_backup": lambda: phone_backup(
                args.get("path", "/sdcard/"), device),
            "phone_backup_status": lambda: phone_backup_status(),
            "sync_folders": lambda: sync_folders(),
        }
        try:
            result: Result = handlers[name]() if name in handlers \
                else {"error": "unknown tool"}
        except Exception as exc:  # never echo exception text to model
            result = {"error": f"tool failed: {type(exc).__name__}"}
        return {"jsonrpc": "2.0", "id": rid,
                "result": {"content": [{
                    "type": "text",
                    "text": json.dumps(result, ensure_ascii=False,
                                       default=str)}]}}

    return {"jsonrpc": "2.0", "id": rid,
            "error": {"code": -32601, "message": "method not found"}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)  # type: ignore[no-untyped-call]
