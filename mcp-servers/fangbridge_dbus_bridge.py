# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Proactive Consciousness v2 — D-Bus Event-Driven + Two-Speed Router.
Architecture: DbusIngressAgent → Two-Speed Router → LLM → MCPDbusOutput → Memory.
Proactive cycle: observe(D-Bus) → reason(LLM) → act(D-Bus write) → remember(Memory).
"""

import json
import os
import re
import subprocess
import sys
import time

from fangbridge_rate_limiter import rate_check

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
LOGS = os.path.expanduser("~/.deepseek/logs")
os.makedirs(LOGS, exist_ok=True)
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")
ENV = {**os.environ}

# ═══ FAST PATH RULES (0 token, <5ms) ═══
FAST_PATH_RULES = {
    "org.freedesktop.NetworkManager.Device.StateChanged": "log_network_event",
    "org.freedesktop.NetworkManager.Connection.Active": "log_network_event",
    "org.freedesktop.login1.Manager.PrepareForSleep": "log_sleep_event",
    "org.freedesktop.UDisks2.Drive.PropertiesChanged": "log_usb_event",
    "org.gnome.ScreenSaver.ActiveChanged": "log_screensaver",
    "org.freedesktop.Notifications.NotificationClosed": "ignore",
}


def fast_path(interface, member, body):
    """Fast path: deterministic rules, 0 token, <5ms."""
    key = f"{interface}.{member}"
    action = FAST_PATH_RULES.get(key, None)

    if action == "log_network_event":
        msg = f"[NET] {interface}.{member}: {str(body)[:200]}"
        with open(f"{LOGS}/dbus-events.log", "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
        return {"routed": "fast", "action": "logged", "msg": msg}

    elif action == "log_sleep_event":
        msg = f"[SLEEP] System sleep/resume: {str(body)[:200]}"
        with open(f"{LOGS}/dbus-events.log", "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
        # Also save state
        subprocess.run(
            ["python3", f"{BASE}/../automations/fangbridge_session_state.py", "save"],
            capture_output=True,
            timeout=10,
        )
        return {"routed": "fast", "action": "state_saved", "msg": msg}

    elif action == "log_usb_event":
        msg = f"[USB] Drive event: {str(body)[:200]}"
        with open(f"{LOGS}/dbus-events.log", "a") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
        return {"routed": "fast", "action": "logged", "msg": msg}

    elif action == "ignore":
        return {"routed": "fast", "action": "ignored"}

    return None  # Not in fast path → send to LLM


# ═══ SLOW PATH (LLM) ═══
def slow_path(event_context):
    """Slow path: use Phi-4 (free) to analyze D-Bus event and decide action."""
    interface = event_context.get("interface", "?")
    member = event_context.get("member", "?")
    body = event_context.get("body", "?")

    prompt = f"""D-Bus event detected:
Interface: {interface}
Member: {member}
Body: {str(body)[:300]}

Available actions: log_event, notify_user, restart_service, investigate, ignore.
Return JSON: {{"action": "...", "reason": "..."}}"""

    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "llm_gateway_call",
                    "arguments": {"prompt": prompt, "provider": "phi4"},
                },
            }
        )
        r = subprocess.run(
            ["python3", f"{BASE}/llm_gateway.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=30,
            env=ENV,
        )
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    llm_data = json.loads(resp["result"]["content"][0]["text"])
                    text = llm_data.get("text", "{}")
                    try:
                        plan = json.loads(text)
                        return {
                            "routed": "llm",
                            "plan": plan,
                            "provider": llm_data.get("provider", "phi4"),
                        }
                    except Exception:
                        return {
                            "routed": "llm",
                            "plan": {"action": "log_event", "reason": "parse_failed"},
                            "raw": text[:100],
                        }
            except Exception:
                pass
    except Exception:
        pass
    return {
        "routed": "llm",
        "plan": {"action": "log_event", "reason": "llm_unavailable"},
    }


# ═══ D-BUS OUTPUT TOOL ═══
# Batch A hardening (Fase252): argv-only, validated D-Bus names/paths,
# session bus by default; system bus only when explicitly requested.
# Arguments are typed lists (signature + scalar values), never a
# free-form string appended to a shell command.
_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+$")
_UNIQUE_RE = re.compile(r"^:[0-9]+\.[0-9]+$")
_MEMBER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PATH_RE = re.compile(r"^/$|^(/[A-Za-z0-9_]+)+$")
_SIGNATURE_RE = re.compile(r"^[ybnqiuxtdsogavh(){}]{1,64}$")


def _valid_name(value, *, allow_unique=False):
    return isinstance(value, str) and len(value) <= 255 and (
        bool(_NAME_RE.match(value))
        or (allow_unique and bool(_UNIQUE_RE.match(value))))


def _valid_member(value):
    return (isinstance(value, str) and len(value) <= 255
            and bool(_MEMBER_RE.match(value)))


def _valid_path(value):
    return (isinstance(value, str) and len(value) <= 1024
            and bool(_PATH_RE.match(value)))


def _bus_flag(bus):
    if bus in ("session", "user"):
        return "--user"
    if bus == "system":
        return "--system"
    return None


def _scalar_args(args):
    """Validate a typed argument list; return argv strings or None."""
    if not isinstance(args, list) or len(args) > 32:
        return None
    out = []
    for arg in args:
        if isinstance(arg, bool):
            out.append("true" if arg else "false")
        elif isinstance(arg, (int, float)):
            out.append(repr(arg))
        elif isinstance(arg, str) and len(arg) <= 1000 and not any(
                ord(c) < 32 or ord(c) == 127 for c in arg):
            out.append(arg)
        else:
            return None
    return out


def dbus_call(service, object_path, interface, method, args=None,
              signature="", bus="session"):
    """Execute a D-Bus method call via busctl (argv only)."""
    flag = _bus_flag(bus)
    if flag is None:
        return {"ok": False, "error": "invalid bus: session|system"}
    if not _valid_name(service, allow_unique=True):
        return {"ok": False, "error": "invalid service"}
    if not _valid_path(object_path):
        return {"ok": False, "error": "invalid object_path"}
    if not _valid_name(interface):
        return {"ok": False, "error": "invalid interface"}
    if not _valid_member(method):
        return {"ok": False, "error": "invalid method"}
    argv = ["busctl", flag, "call", service, object_path, interface, method]
    if args:
        values = _scalar_args(args)
        if values is None or not _SIGNATURE_RE.match(signature or ""):
            return {"ok": False,
                    "error": "invalid args/signature: typed list required"}
        argv += [signature, *values]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"ok": False, "error": str(e)}
    return {"ok": r.returncode == 0, "output": r.stdout.strip()[:200],
            "bus": bus, "service": service, "method": method}


def dbus_emit(signal_interface, signal_member, body="", bus="session"):
    """Emit a custom D-Bus signal (session bus by default)."""
    if bus not in ("session", "user", "system"):
        return {"ok": False, "error": "invalid bus: session|system"}
    if not _valid_name(signal_interface):
        return {"ok": False, "error": "invalid interface"}
    if not _valid_member(signal_member):
        return {"ok": False, "error": "invalid member"}
    if not isinstance(body, str) or len(body) > 1000 or any(
            ord(c) < 32 or ord(c) == 127 for c in body):
        return {"ok": False, "error": "invalid body"}
    argv = ["gdbus", "emit",
            "--system" if bus == "system" else "--session",
            "--object-path", "/com/fangbridge",
            "--signal", f"{signal_interface}.{signal_member}"]
    if body:
        argv.append(body)
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"ok": False, "error": str(e)}
    return {"ok": r.returncode == 0, "bus": bus,
            "signal": f"{signal_interface}.{signal_member}"}


def dbus_property(service, object_path, interface, property_name,
                  action="get", value=None, signature="", bus="session"):
    """Get or set a D-Bus property (session bus by default)."""
    flag = _bus_flag(bus)
    if flag is None:
        return {"ok": False, "error": "invalid bus: session|system"}
    if not _valid_name(service, allow_unique=True):
        return {"ok": False, "error": "invalid service"}
    if not _valid_path(object_path):
        return {"ok": False, "error": "invalid object_path"}
    if not _valid_name(interface):
        return {"ok": False, "error": "invalid interface"}
    if not _valid_member(property_name):
        return {"ok": False, "error": "invalid property_name"}
    if action == "get":
        argv = ["busctl", flag, "get-property", service, object_path,
                interface, property_name]
    elif action == "set":
        values = _scalar_args([value])
        if values is None or not _SIGNATURE_RE.match(signature or ""):
            return {"ok": False,
                    "error": "set requires signature and scalar value"}
        argv = ["busctl", flag, "set-property", service, object_path,
                interface, property_name, signature, values[0]]
    else:
        return {"ok": False, "error": "invalid action: get|set"}
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"ok": False, "error": str(e)}
    return {"ok": r.returncode == 0, "output": r.stdout.strip()[:200],
            "bus": bus}


# ═══ PROACTIVE EVENT HANDLER ═══
def handle_dbus_event(interface, member, body, sender=""):
    """Main entry point for D-Bus events: Fast Path → Slow Path → Act → Remember."""
    event = {
        "interface": interface,
        "member": member,
        "body": str(body)[:500],
        "sender": sender,
        "ts": time.time(),
    }

    # 1. OBSERVE: already received the event

    # 2. REASON: Two-Speed Router
    fast_result = fast_path(interface, member, body)
    if fast_result:
        event["router"] = fast_result
        return event  # Fast path done

    # 3. REASON: Slow Path (LLM)
    llm_decision = slow_path(event)
    event["router"] = llm_decision

    # 4. ACT: Execute LLM's decision
    plan = llm_decision.get("plan", {})
    action = plan.get("action", "ignore")

    if action == "notify_user":
        subprocess.run(
            [
                "notify-send",
                "FangBridge D-Bus",
                f"{interface}.{member}: {plan.get('reason', '')[:200]}",
            ],
            env={
                **os.environ,
                "DISPLAY": ":0",
                "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
            },
            timeout=5,
        )
        event["acted"] = "notified"

    # 5. REMEMBER: save to memory
    insight = f"D-Bus event: {interface}.{member} → {json.dumps(plan)}"
    try:
        req = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "memory_store",
                    "arguments": {
                        "content": insight,
                        "collection": "observation",
                        "tags": ["dbus-event", "proactive"],
                    },
                },
            }
        )
        subprocess.run(
            ["python3", f"{BASE}/fangbridge_memory.py"],
            input=req + "\n",
            capture_output=True,
            text=True,
            timeout=15,
            env=ENV,
        )
        event["remembered"] = True
    except Exception:
        pass

    return event


# ═══ MCP ═══
def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if not rate_check(req.get("client_ip", "127.0.0.1")):
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "error": {"code": 429, "message": "Too Many Requests"},
        }
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "dbus_event",
                        "description": "Handle a D-Bus event (Two-Speed Router: Fast→LLM→Act→Remember)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "interface": {"type": "string"},
                                "member": {"type": "string"},
                                "body": {"type": "string"},
                            },
                            "required": ["interface", "member"],
                        },
                    },
                    {
                        "name": "dbus_call",
                        "description": "Execute D-Bus method call",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "service": {"type": "string"},
                                "object_path": {"type": "string"},
                                "interface": {"type": "string"},
                                "method": {"type": "string"},
                                "args": {"type": "array"},
                                "signature": {"type": "string"},
                                "bus": {"type": "string",
                                        "enum": ["session", "system"]},
                            },
                            "required": [
                                "service",
                                "object_path",
                                "interface",
                                "method",
                            ],
                        },
                    },
                    {
                        "name": "dbus_emit",
                        "description": "Emit custom D-Bus signal",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "interface": {"type": "string"},
                                "member": {"type": "string"},
                                "body": {"type": "string"},
                                "bus": {"type": "string",
                                        "enum": ["session", "system"]},
                            },
                            "required": ["interface", "member"],
                        },
                    },
                    {
                        "name": "dbus_property",
                        "description": "Get or set D-Bus property",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "service": {"type": "string"},
                                "object_path": {"type": "string"},
                                "interface": {"type": "string"},
                                "property_name": {"type": "string"},
                                "action": {"type": "string",
                                           "enum": ["get", "set"]},
                                "value": {},
                                "signature": {"type": "string"},
                                "bus": {"type": "string",
                                        "enum": ["session", "system"]},
                            },
                            "required": [
                                "service",
                                "object_path",
                                "interface",
                                "property_name",
                            ],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "dbus_event":
            r = handle_dbus_event(
                a["interface"], a["member"], a.get("body", ""), a.get("sender", "")
            )
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(r, indent=2)}]
                },
            }
        elif t == "dbus_call":
            r = dbus_call(
                a.get("service", ""), a.get("object_path", ""),
                a.get("interface", ""), a.get("method", ""),
                a.get("args"), a.get("signature", ""),
                a.get("bus", "session"),
            )
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "dbus_emit":
            r = dbus_emit(a.get("interface", ""), a.get("member", ""), a.get("body", ""), a.get("bus", "session"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "dbus_property":
            r = dbus_property(
                a.get("service", ""), a.get("object_path", ""),
                a.get("interface", ""), a.get("property_name", ""),
                a.get("action", "get"), a.get("value"),
                a.get("signature", ""), a.get("bus", "session"),
            )
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            resp = handle(req)
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "error": {"code": -32000, "message": str(e)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
