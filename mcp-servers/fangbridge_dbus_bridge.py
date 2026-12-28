# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Proactive Consciousness v2 — D-Bus Event-Driven + Two-Speed Router.
Architecture: DbusIngressAgent → Two-Speed Router → LLM → MCPDbusOutput → Memory.
Proactive cycle: observe(D-Bus) → reason(LLM) → act(D-Bus write) → remember(Memory).
"""

import json
import os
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
def dbus_call(service, object_path, interface, method, args=""):
    """Execute a D-Bus method call via busctl."""
    cmd = f"busctl call {service} {object_path} {interface} {method} {args}"
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        return {
            "ok": r.returncode == 0,
            "output": r.stdout.strip()[:200],
            "command": cmd,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def dbus_emit(signal_interface, signal_member, body=""):
    """Emit a custom D-Bus signal."""
    # Use gdbus for signal emission
    cmd = f"gdbus emit --system --object-path /com/fangbridge --signal {signal_interface}.{signal_member} '{body}'"
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        return {"ok": True, "signal": f"{signal_interface}.{signal_member}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def dbus_property(
    service, object_path, interface, property_name, action="get", value=None
):
    """Get or set a D-Bus property."""
    if action == "get":
        cmd = f"busctl get-property {service} {object_path} {interface} {property_name}"
    else:
        cmd = f"busctl set-property {service} {object_path} {interface} {property_name} {value}"
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        return {"ok": r.returncode == 0, "output": r.stdout.strip()[:200]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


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
                                "action": {"type": "string"},
                                "value": {"type": "string"},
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
                a["service"],
                a["object_path"],
                a["interface"],
                a["method"],
                a.get("args", ""),
            )
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "dbus_emit":
            r = dbus_emit(a["interface"], a["member"], a.get("body", ""))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "dbus_property":
            r = dbus_property(
                a["service"],
                a["object_path"],
                a["interface"],
                a["property_name"],
                a.get("action", "get"),
                a.get("value"),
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
