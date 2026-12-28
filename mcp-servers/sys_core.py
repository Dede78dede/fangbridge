# mypy: ignore-errors
#!/usr/bin/env python3
"""
sys-core MCP server — DeepSeek TUI system bridge.
Exposes system_info, file_batch, shell_safe, notify_desktop.
Pure stdlib, no external dependencies.
Protocol: MCP 2024-11-05 over stdio (line-delimited JSON-RPC).
"""

import json
import os
import platform
import socket
import subprocess
import sys
import time
from pathlib import Path

VERSION = "0.2.0"
SERVER_NAME = "sys-core"

# ─── MCP Protocol ────────────────────────────────────────────────────────────


def send_response(id_, result):
    msg = json.dumps({"jsonrpc": "2.0", "id": id_, "result": result})
    sys.stdout.write(msg + "\n")
    sys.stdout.flush()


def send_error(id_, code, message):
    msg = json.dumps(
        {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}
    )
    sys.stdout.write(msg + "\n")
    sys.stdout.flush()


def read_message():
    """Read one JSON-RPC message from stdin (line-delimited)."""
    line = sys.stdin.readline()
    if not line:
        return None
    line = line.strip()
    if not line:
        return None
    return json.loads(line)


# ─── Tool implementations ─────────────────────────────────────────────────────


def tool_system_info(args):
    """Return RAM, CPU, disk, process info."""
    info = {
        "hostname": platform.node(),
        "platform": platform.platform(),
        "python": platform.python_version(),
    }
    # RAM via /proc/meminfo
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    info["ram_total_mb"] = int(line.split()[1]) // 1024
                elif line.startswith("MemAvailable:"):
                    info["ram_available_mb"] = int(line.split()[1]) // 1024
    except Exception:
        pass
    # Disk
    try:
        stat = os.statvfs(os.path.expanduser("~"))
        info["disk_total_gb"] = round((stat.f_frsize * stat.f_blocks) / (1024**3), 1)
        info["disk_free_gb"] = round((stat.f_frsize * stat.f_bavail) / (1024**3), 1)
        info["disk_used_pct"] = round((1 - stat.f_bavail / stat.f_blocks) * 100, 1)
    except Exception:
        pass
    # CPU count
    info["cpu_count"] = os.cpu_count() or 0
    # Load average
    try:
        info["loadavg"] = os.getloadavg()
    except Exception:
        pass
    return info


def tool_file_batch(args):
    """List, read, or search files in a directory tree."""
    action = args.get("action", "list")
    target = os.path.expanduser(args.get("path", "."))
    pattern = args.get("pattern", "*")
    max_results = int(args.get("max_results", 50))

    if not os.path.exists(target):
        return {"error": f"Path not found: {target}"}

    if action == "list":
        entries = []
        try:
            for entry in sorted(Path(target).iterdir()):
                if max_results and len(entries) >= max_results:
                    break
                st = entry.stat()
                entries.append(
                    {
                        "name": entry.name,
                        "type": "dir" if entry.is_dir() else "file",
                        "size": st.st_size,
                        "modified": st.st_mtime,
                    }
                )
        except PermissionError as e:
            return {"error": str(e)}
        return {"path": target, "count": len(entries), "entries": entries}

    elif action == "read":
        try:
            with open(target) as f:
                content = f.read(max_results * 1024)  # max_results as KB limit
            return {"path": target, "size": len(content), "content": content}
        except Exception as e:
            return {"error": str(e)}

    elif action == "search":
        import fnmatch

        results = []
        try:
            for root, dirs, files in os.walk(target):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for name in files:
                    if fnmatch.fnmatch(name, pattern):
                        results.append(os.path.join(root, name))
                        if len(results) >= max_results:
                            break
                if len(results) >= max_results:
                    break
        except PermissionError:
            pass
        return {
            "path": target,
            "pattern": pattern,
            "count": len(results),
            "matches": results,
        }

    return {"error": f"Unknown action: {action}"}


def tool_shell_safe(args):
    """Execute a shell command with timeout and sandbox constraints."""
    command = args.get("command", "")
    timeout = int(args.get("timeout", 30))
    cwd = os.path.expanduser(args.get("cwd", "."))
    stdin_input = args.get("stdin", None)

    # Safety: block potentially destructive patterns
    dangerous = ["rm -rf /", "mkfs.", "dd if=", "> /dev/sda", ":(){ :|:& };:"]
    cmd_lower = command.lower()
    for d in dangerous:
        if d in cmd_lower:
            return {"error": f"Blocked dangerous pattern: {d}"}

    try:
        if stdin_input:
            result = subprocess.run(
                command,
                shell=True,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
                input=stdin_input,
            )
        else:
            result = subprocess.run(
                command,
                shell=True,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        return {
            "command": command,
            "returncode": result.returncode,
            "stdout": result.stdout[-8000:],  # truncate
            "stderr": result.stderr[-4000:],
            "truncated": len(result.stdout) > 8000 or len(result.stderr) > 4000,
        }
    except subprocess.TimeoutExpired:
        return {"error": f"Command timed out after {timeout}s", "command": command}
    except Exception as e:
        return {"error": str(e), "command": command}


def tool_notify_desktop(args):
    """Send a desktop notification via notify-send (D-Bus)."""
    title = args.get("title", "DeepSeek TUI")
    body = args.get("body", "")
    urgency = args.get("urgency", "normal")  # low, normal, critical

    try:
        subprocess.run(
            ["notify-send", "-u", urgency, title, body], capture_output=True, timeout=5
        )
        return {"sent": True, "title": title}
    except FileNotFoundError:
        return {"error": "notify-send not available on this system"}
    except Exception as e:
        return {"error": str(e)}


def tool_file_watch(args):
    """Monitor a directory for recent changes via stat polling."""
    target = os.path.expanduser(args.get("path", "."))
    minutes = int(args.get("minutes", 60))
    max_files = int(args.get("max_files", 100))

    if not os.path.isdir(target):
        return {"error": f"Not a directory: {target}"}

    cutoff = time.time() - (minutes * 60)
    changed = []
    try:
        for entry in sorted(Path(target).iterdir()):
            if len(changed) >= max_files:
                break
            try:
                st = entry.stat()
                if st.st_mtime >= cutoff:
                    changed.append(
                        {
                            "name": entry.name,
                            "type": "dir" if entry.is_dir() else "file",
                            "size": st.st_size,
                            "modified": st.st_mtime,
                            "age_seconds": round(time.time() - st.st_mtime),
                        }
                    )
            except OSError:
                pass
    except PermissionError as e:
        return {"error": str(e)}

    return {
        "path": target,
        "minutes": minutes,
        "cutoff": cutoff,
        "count": len(changed),
        "files": changed,
    }


def tool_process_manage(args):
    """Start, stop, or list processes."""
    action = args.get("action", "list")
    name_filter = args.get("name", "")

    if action == "list":
        try:
            result = subprocess.run(
                ["ps", "aux", "--no-headers"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            lines = result.stdout.strip().split("\n")
            processes = []
            for line in lines:
                if name_filter and name_filter.lower() not in line.lower():
                    continue
                if len(processes) >= 50:
                    break
                parts = line.split(None, 10)
                if len(parts) >= 11:
                    processes.append(
                        {
                            "user": parts[0],
                            "pid": int(parts[1]),
                            "cpu": parts[2],
                            "mem": parts[3],
                            "vsz": parts[4],
                            "rss": parts[5],
                            "tty": parts[6],
                            "stat": parts[7],
                            "start": parts[8],
                            "time": parts[9],
                            "command": parts[10][:120],
                        }
                    )
            return {
                "action": "list",
                "filter": name_filter or "*",
                "count": len(processes),
                "processes": processes,
            }
        except Exception as e:
            return {"error": str(e)}

    elif action == "start":
        command = args.get("command", "")
        if not command:
            return {"error": "command required for start action"}
        try:
            proc = subprocess.Popen(
                command,
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return {"action": "start", "pid": proc.pid, "command": command}
        except Exception as e:
            return {"error": str(e)}

    elif action == "stop":
        pid = int(args.get("pid", 0))
        sig = int(args.get("signal", 15))  # SIGTERM default
        if pid <= 0:
            return {"error": "Valid pid required for stop action"}
        try:
            os.kill(pid, sig)
            return {"action": "stop", "pid": pid, "signal": sig}
        except ProcessLookupError:
            return {"error": f"No process with pid {pid}"}
        except PermissionError:
            return {"error": f"Permission denied for pid {pid}"}

    elif action == "signal":
        sig_map = {
            "SIGHUP": 1,
            "SIGINT": 2,
            "SIGQUIT": 3,
            "SIGKILL": 9,
            "SIGTERM": 15,
            "SIGSTOP": 19,
            "SIGCONT": 18,
        }
        return {"signals": sig_map}

    return {"error": f"Unknown action: {action}"}


def tool_network_diag(args):
    """Network diagnostics: ping, dns lookup, port check, interface info."""
    action = args.get("action", "ping")
    target = args.get("target", "8.8.8.8")
    port = int(args.get("port", 80))
    timeout = int(args.get("timeout", 10))

    if action == "ping":
        count = int(args.get("count", 3))
        try:
            result = subprocess.run(
                ["ping", "-c", str(count), "-W", str(timeout), target],
                capture_output=True,
                text=True,
                timeout=timeout + 5,
            )
            lines = result.stdout.strip().split("\n")
            stats = lines[-2:] if len(lines) >= 2 else lines
            return {
                "action": "ping",
                "target": target,
                "alive": result.returncode == 0,
                "returncode": result.returncode,
                "summary": stats,
            }
        except subprocess.TimeoutExpired:
            return {"error": f"Ping timed out after {timeout}s", "action": "ping"}
        except Exception as e:
            return {"error": str(e)}

    elif action == "dns":
        try:
            import socket as sock

            result = sock.getaddrinfo(target, None, sock.AF_UNSPEC, sock.SOCK_STREAM)
            ips = list(set(addr[4][0] for addr in result))
            return {"action": "dns", "hostname": target, "ips": ips, "count": len(ips)}
        except sock.gaierror as e:
            return {"action": "dns", "hostname": target, "error": str(e)}

    elif action == "port":
        try:
            sock_obj = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock_obj.settimeout(timeout)
            start = time.time()
            result_code = sock_obj.connect_ex((target, port))
            elapsed = round((time.time() - start) * 1000)
            sock_obj.close()
            return {
                "action": "port",
                "host": target,
                "port": port,
                "open": result_code == 0,
                "latency_ms": elapsed if result_code == 0 else None,
            }
        except socket.gaierror as e:
            return {"action": "port", "host": target, "port": port, "error": str(e)}
        except Exception as e:
            return {"error": str(e)}

    elif action == "interfaces":
        try:
            result = subprocess.run(
                ["ip", "-brief", "addr"], capture_output=True, text=True, timeout=5
            )
            return {"action": "interfaces", "output": result.stdout.strip()}
        except Exception as e:
            return {"error": str(e)}

    return {"error": f"Unknown action: {action}"}


def tool_cron_schedule(args):
    """Register or list recurring tasks via systemd user timers."""
    action = args.get("action", "list")

    timer_dir = os.path.expanduser("~/.config/systemd/user")
    os.makedirs(timer_dir, exist_ok=True)

    if action == "list":
        try:
            result = subprocess.run(
                ["systemctl", "--user", "list-timers", "--no-pager", "--no-legend"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return {"action": "list", "timers": result.stdout.strip()}
        except Exception as e:
            return {"error": str(e)}

    elif action == "register":
        name = args.get("name", "")
        command_str = args.get("command", "")
        schedule = args.get(
            "schedule", "hourly"
        )  # hourly, daily, weekly, monthly, or OnCalendar spec

        if not name or not command_str:
            return {"error": "name and command required for register action"}

        # Map schedule to OnCalendar
        cal_map = {
            "minutely": "*:*",
            "hourly": "hourly",
            "daily": "daily",
            "weekly": "weekly",
            "monthly": "monthly",
        }
        on_calendar = cal_map.get(schedule, schedule)

        service_name = f"fangbridge-{name}.service"
        timer_name = f"fangbridge-{name}.timer"

        service_content = f"""[Unit]
Description=FangBridge scheduled task: {name}

[Service]
Type=oneshot
ExecStart={command_str}
StandardOutput=journal
"""

        timer_content = f"""[Unit]
Description=FangBridge timer: {name}

[Timer]
OnCalendar={on_calendar}
Persistent=true

[Install]
WantedBy=timers.target
"""

        service_path = os.path.join(timer_dir, service_name)
        timer_path = os.path.join(timer_dir, timer_name)

        with open(service_path, "w") as f:
            f.write(service_content)
        with open(timer_path, "w") as f:
            f.write(timer_content)

        # Enable and start
        try:
            subprocess.run(
                ["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=5
            )
            subprocess.run(
                ["systemctl", "--user", "enable", timer_name],
                capture_output=True,
                timeout=5,
            )
            subprocess.run(
                ["systemctl", "--user", "start", timer_name],
                capture_output=True,
                timeout=5,
            )
            return {
                "action": "register",
                "name": name,
                "schedule": schedule,
                "service": service_name,
                "timer": timer_name,
                "enabled": True,
            }
        except Exception as e:
            return {"error": f"systemctl failed: {e}"}

    elif action == "remove":
        name = args.get("name", "")
        if not name:
            return {"error": "name required for remove action"}

        service_name = f"fangbridge-{name}.service"
        timer_name = f"fangbridge-{name}.timer"

        try:
            subprocess.run(
                ["systemctl", "--user", "stop", timer_name],
                capture_output=True,
                timeout=5,
            )
            subprocess.run(
                ["systemctl", "--user", "disable", timer_name],
                capture_output=True,
                timeout=5,
            )
            os.remove(os.path.join(timer_dir, service_name))
            os.remove(os.path.join(timer_dir, timer_name))
            subprocess.run(
                ["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=5
            )
            return {"action": "remove", "name": name}
        except Exception as e:
            return {"error": str(e)}

    return {"error": f"Unknown action: {action}"}


# ─── Tool registry ────────────────────────────────────────────────────────────

TOOLS = {
    "system_info": {
        "fn": tool_system_info,
        "schema": {
            "name": "system_info",
            "description": "Get system information: RAM, disk, CPU, load average, hostname.",
            "inputSchema": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    "file_batch": {
        "fn": tool_file_batch,
        "schema": {
            "name": "file_batch",
            "description": "Batch file operations: list directory, read file content, or search files by pattern.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "read", "search"],
                        "description": "Operation: list (directory listing), read (file content), search (find by pattern)",
                    },
                    "path": {
                        "type": "string",
                        "description": "Target file or directory path",
                    },
                    "pattern": {
                        "type": "string",
                        "description": "File pattern for search action (glob, e.g. '*.py')",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum results to return (default: 50)",
                    },
                },
                "required": ["action", "path"],
            },
        },
    },
    "shell_safe": {
        "fn": tool_shell_safe,
        "schema": {
            "name": "shell_safe",
            "description": "Execute a shell command with timeout and safety checks. Blocks known dangerous patterns.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds (default: 30)",
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Working directory (default: current)",
                    },
                    "stdin": {
                        "type": "string",
                        "description": "Optional stdin to pipe to the command",
                    },
                },
                "required": ["command"],
            },
        },
    },
    "notify_desktop": {
        "fn": tool_notify_desktop,
        "schema": {
            "name": "notify_desktop",
            "description": "Send a desktop notification via notify-send (D-Bus).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Notification title",
                    },
                    "body": {
                        "type": "string",
                        "description": "Notification body text",
                    },
                    "urgency": {
                        "type": "string",
                        "enum": ["low", "normal", "critical"],
                        "description": "Urgency level (default: normal)",
                    },
                },
                "required": ["title"],
            },
        },
    },
    "file_watch": {
        "fn": tool_file_watch,
        "schema": {
            "name": "file_watch",
            "description": "Monitor a directory for recent file changes via stat polling. Returns files modified in the last N minutes.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory to monitor",
                    },
                    "minutes": {
                        "type": "integer",
                        "description": "How many minutes back to check (default: 60)",
                    },
                    "max_files": {
                        "type": "integer",
                        "description": "Maximum files to return (default: 100)",
                    },
                },
                "required": ["path"],
            },
        },
    },
    "process_manage": {
        "fn": tool_process_manage,
        "schema": {
            "name": "process_manage",
            "description": "Manage system processes: list (all or filtered), start (background), stop (signal), or list available signals.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "start", "stop", "signal"],
                        "description": "Operation: list processes, start a command, stop by pid, or list signal names",
                    },
                    "name": {
                        "type": "string",
                        "description": "Process name filter for list action",
                    },
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute for start action",
                    },
                    "pid": {
                        "type": "integer",
                        "description": "Process ID to stop",
                    },
                    "signal": {
                        "type": "integer",
                        "description": "Signal number (default: 15 SIGTERM)",
                    },
                },
                "required": ["action"],
            },
        },
    },
    "network_diag": {
        "fn": tool_network_diag,
        "schema": {
            "name": "network_diag",
            "description": "Network diagnostics: ping, DNS lookup, TCP port check, network interfaces.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["ping", "dns", "port", "interfaces"],
                        "description": "Diagnostic: ping (ICMP), dns (resolve hostname), port (TCP connect), interfaces (ip addr)",
                    },
                    "target": {
                        "type": "string",
                        "description": "Target hostname or IP address",
                    },
                    "port": {
                        "type": "integer",
                        "description": "TCP port for port check (default: 80)",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds (default: 10)",
                    },
                    "count": {
                        "type": "integer",
                        "description": "Number of ping packets (default: 3)",
                    },
                },
                "required": ["action", "target"],
            },
        },
    },
    "cron_schedule": {
        "fn": tool_cron_schedule,
        "schema": {
            "name": "cron_schedule",
            "description": "Manage recurring scheduled tasks via systemd user timers. Register, list, or remove scheduled commands.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["list", "register", "remove"],
                        "description": "Operation: list timers, register a new scheduled task, remove a task",
                    },
                    "name": {
                        "type": "string",
                        "description": "Task name (used for register/remove)",
                    },
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute on schedule",
                    },
                    "schedule": {
                        "type": "string",
                        "description": "Schedule: minutely, hourly, daily, weekly, monthly, or systemd OnCalendar spec",
                    },
                },
                "required": ["action"],
            },
        },
    },
}


# ─── Request handlers ─────────────────────────────────────────────────────────


def handle_initialize(id_, params):
    return {
        "protocolVersion": "2024-11-05",
        "capabilities": {
            "tools": {},
        },
        "serverInfo": {
            "name": SERVER_NAME,
            "version": VERSION,
        },
    }


def handle_tools_list(id_, params):
    return {"tools": [t["schema"] for t in TOOLS.values()]}


def handle_tools_call(id_, params):
    tool_name = params.get("name", "")
    tool_args = params.get("arguments", {})

    if tool_name not in TOOLS:
        return {
            "content": [{"type": "text", "text": f"Unknown tool: {tool_name}"}],
            "isError": True,
        }

    try:
        result = TOOLS[tool_name]["fn"](tool_args)
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(result, indent=2, ensure_ascii=False),
                }
            ],
            "isError": "error" in result if isinstance(result, dict) else False,
        }
    except Exception as e:
        return {"content": [{"type": "text", "text": str(e)}], "isError": True}


METHODS = {
    "initialize": handle_initialize,
    "tools/list": handle_tools_list,
    "tools/call": handle_tools_call,
}


# ─── Main loop ─────────────────────────────────────────────────────────────────


def main():
    # Log startup to stderr (does not interfere with MCP on stdout)
    print(f"[{SERVER_NAME}] v{VERSION} starting, pid={os.getpid()}", file=sys.stderr)
    print(f"[{SERVER_NAME}] {len(TOOLS)} tools registered", file=sys.stderr)

    while True:
        msg = read_message()
        if msg is None:
            break

        id_ = msg.get("id")
        method = msg.get("method", "")

        # Handle notifications (no id) silently
        if id_ is None:
            if method == "notifications/initialized":
                print(f"[{SERVER_NAME}] client initialized", file=sys.stderr)
            continue

        handler = METHODS.get(method)
        if handler is None:
            send_error(id_, -32601, f"Method not found: {method}")
            continue

        try:
            result = handler(id_, msg.get("params", {}))
            send_response(id_, result)
        except Exception as e:
            send_error(id_, -32603, str(e))


if __name__ == "__main__":
    main()
