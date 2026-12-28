"""
FangBridge SudoManager — Elegant one-time password with ticket caching.

Flow:
  1. On first privileged operation: prompt password via terminal or GUI dialog
  2. Cache sudo ticket (sudo -v refreshes timestamp, valid ~15 min)
  3. Subsequent ops use sudo -n (non-interactive, uses cached ticket)
  4. On ticket expiry: auto re-prompt or fallback gracefully

Usage:
    from fangbridge.sudo_manager import SudoManager
    sudo = SudoManager()
    if sudo.ensure_ticket():
        sudo.run("echo 3 > /proc/sys/vm/drop_caches", "drop caches")
"""

import json
import os
from typing import Any
import subprocess
import time
from typing import Optional

TICKET_FILE = os.path.expanduser("~/.deepseek/data/.sudo_ticket")
TICKET_TIMEOUT = 600  # 10 minutes before re-prompt

class SudoManager:
    """Manages sudo access with one-time password + ticket caching."""

    def __init__(self) -> None:
        self._ticket_active = False
        self._ticket_time = 0.0
        self._load_ticket()

    def _load_ticket(self) -> None:
        """Check if we have a valid cached ticket."""
        if os.path.exists(TICKET_FILE):
            try:
                with open(TICKET_FILE) as f:
                    data = json.load(f)
                    # Ticket valid for TICKET_TIMEOUT seconds
                    if time.time() - data.get("ts", 0) < TICKET_TIMEOUT:
                        # Verify ticket is still valid with sudo
                        r = subprocess.run(["sudo", "-n", "true"], capture_output=True, timeout=3)
                        if r.returncode == 0:
                            self._ticket_active = True
                            self._ticket_time = data["ts"]
            except Exception:
                pass

    def _save_ticket(self) -> None:
        """Save ticket timestamp to file."""
        os.makedirs(os.path.dirname(TICKET_FILE), exist_ok=True)
        with open(TICKET_FILE, "w") as f:
            json.dump({"ts": time.time()}, f)
        self._ticket_active = True
        self._ticket_time = time.time()

    def has_ticket(self) -> bool:
        """Check if we currently have a valid sudo ticket."""
        if self._ticket_active:
            # Re-verify
            r = subprocess.run(["sudo", "-n", "true"], capture_output=True, timeout=3)
            if r.returncode == 0:
                return True
            self._ticket_active = False
        return False

    def request_password(self, method: str = "auto") -> bool:
        """
        Request sudo password once. Methods:
          - "terminal": uses getpass (works in TTY)
          - "gui": uses pkexec or zenity dialog
          - "auto": tries terminal first, falls back to gui
        """
        if method in ("auto", "terminal"):
            try:
                import getpass
                print("\n🔐 FangBridge needs sudo access for system maintenance.")
                print("   (drop caches, restart services, fix permissions)")
                password = getpass.getpass("   Sudo password (hidden): ")

                # Validate password via sudo -S
                r = subprocess.run(
                    ["sudo", "-S", "-v"],
                    input=password + "\n",
                    capture_output=True, text=True, timeout=10
                )
                if r.returncode == 0:
                    self._save_ticket()
                    print("   ✅ Ticket cached (valid 10 min)\n")
                    return True
                else:
                    print("   ❌ Invalid password\n")
                    return False
            except (EOFError, KeyboardInterrupt):
                print("\n   ⚠️ Cancelled\n")
                return False
            except Exception:
                if method == "terminal":
                    return False

        if method in ("auto", "gui"):
            try:
                # Try pkexec first
                r = subprocess.run(
                    ["pkexec", "true"],
                    capture_output=True, text=True, timeout=15
                )
                if r.returncode == 0:
                    self._save_ticket()
                    return True
            except Exception:
                pass

            try:
                # Try zenity (GUI password dialog)
                import subprocess
                r = subprocess.run(
                    ["zenity", "--password", "--title=FangBridge Sudo"],
                    capture_output=True, text=True, timeout=30
                )
                if r.returncode == 0 and r.stdout.strip():
                    password = r.stdout.strip()
                    r2 = subprocess.run(
                        ["sudo", "-S", "-v"],
                        input=password + "\n",
                        capture_output=True, text=True, timeout=10
                    )
                    if r2.returncode == 0:
                        self._save_ticket()
                        return True
            except Exception:
                pass

        return False

    def ensure_ticket(self) -> bool:
        """Ensure we have a valid sudo ticket, requesting if needed."""
        if self.has_ticket():
            return True
        return self.request_password()

    def run(self, command: str, description: str = "") -> dict[str, Any]:
        """
        Run a command with sudo. Returns {"ok": True/False, "output": str}.
        Auto-requests password on first use.
        """
        if not self.ensure_ticket():
            return {"ok": False, "output": "no sudo ticket", "description": description}

        try:
            r = subprocess.run(
                f"sudo -n {command}",
                shell=True, capture_output=True, text=True, timeout=15  # nosec B602
            )
            return {
                "ok": r.returncode == 0,
                "output": (r.stdout.strip() or r.stderr.strip())[:200],
                "description": description,
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "output": "timeout", "description": description}
        except Exception as e:
            return {"ok": False, "output": str(e)[:100], "description": description}

    def drop_caches(self) -> dict[str, Any]:
        """Free page cache, dentries, inodes."""
        return self.run("sync && echo 3 > /proc/sys/vm/drop_caches", "drop_caches")

    def restart_service(self, service: str) -> dict[str, Any]:
        """Restart a systemd service."""
        return self.run(f"systemctl restart {service}", f"restart {service}")

    def ticket_status(self) -> dict[str, Any]:
        """Current ticket status."""
        remaining = 0.0
        if self._ticket_active:
            remaining = max(0, TICKET_TIMEOUT - (time.time() - self._ticket_time))
        return {
            "active": self.has_ticket(),
            "remaining_s": int(remaining),
            "method": "sudo timestamp",
        }


# Singleton
_sudo_mgr: Optional[SudoManager] = None

def get_sudo() -> SudoManager:
    global _sudo_mgr
    if _sudo_mgr is None:
        _sudo_mgr = SudoManager()
    return _sudo_mgr
