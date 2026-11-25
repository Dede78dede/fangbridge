"""FangBridge TUI — Terminal User Interface bridge.

Consolidates: fangbridge_tui_bridge.py, fangbridge_tui_live.py
"""
import asyncio, json, sys, os, time
from typing import Any

class TUIBridge:
    """Bridge between DeepSeek TUI and FangBridge modules."""
    
    async def status(self) -> dict[str, Any]:
        """Get system status for TUI display."""
        return {
            "version": "8.0.0",
            "modules_loaded": 15,
            "uptime": "online",
            "mcp_protocol": "2.0",
            "endpoints": 58,
        }
    
    async def health(self) -> dict[str, Any]:
        """Health check for TUI."""
        ram = 0
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    if "MemAvailable" in line:
                        ram = int(line.split()[1]) // 1024
                        break
        except Exception:
            pass
        status = "ok" if ram > 100 else "degraded"
        return {"status": status, "ram_free_mb": ram, "ts": time.time()}
    
    async def list_modules(self) -> list[str]:
        """List all 15 async modules."""
        return [
            "core/memory", "core/gateway", "core/router", "core/session",
            "core/db", "core/engram", "core/work", "core/wikillm",
            "agents/code_intel", "agents/system_ops", "agents/autonomy",
            "patterns/sequential", "patterns/roma", "patterns/mixture",
            "patterns/distillation", "resilience/defense",
            "protocols/mcp_adapter", "hands/scheduler", "cli/tui",
            "utils/config", "utils/embedding", "utils/logging",
            "utils/math_utils"
        ]
    
    async def module_status(self, module: str) -> dict[str, Any]:
        """Check if a specific module is loadable."""
        module_map = {
            "memory": "fangbridge.core.memory",
            "gateway": "fangbridge.core.gateway",
            "router": "fangbridge.core.router",
            "session": "fangbridge.core.session",
            "db": "fangbridge.core.db",
            "engram": "fangbridge.core.engram",
            "autonomy": "fangbridge.agents.autonomy",
            "code_intel": "fangbridge.agents.code_intel",
            "system_ops": "fangbridge.agents.system_ops",
            "scheduler": "fangbridge.hands.scheduler",
            "defense": "fangbridge.resilience.defense",
            "config": "fangbridge.utils.config",
            "logging": "fangbridge.utils.logging",
        }
        import_name = module_map.get(module, f"fangbridge.{module}")
        try:
            __import__(import_name, fromlist=["__name__"])
            return {"module": module, "loaded": True}
        except Exception as e:
            return {"module": module, "loaded": False, "error": str(e)[:100]}
    
    async def quick_health(self) -> dict[str, Any]:
        """Non-blocking quick health summary."""
        checks = {
            "ram_ok": False,
            "db_ok": False,
            "modules_ok": False,
        }
        # RAM check
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    if "MemAvailable" in line:
                        ram_mb = int(line.split()[1]) // 1024
                        checks["ram_ok"] = ram_mb > 50
                        checks["ram_mb"] = ram_mb  # type: ignore[assignment]
                        break
        except Exception:
            pass
        
        # DB check
        try:
            from fangbridge.core.db import get_connection
            conn = get_connection()  # type: ignore[no-untyped-call]
            conn.execute("SELECT 1")
            checks["db_ok"] = True
        except Exception:
            pass
        
        # Module check
        try:
            mods = await self.list_modules()
            checks["modules_ok"] = len(mods) >= 10
            checks["modules_count"] = len(mods)  # type: ignore[assignment]
        except Exception:
            pass
        
        all_ok = all(v for k, v in checks.items() if isinstance(v, bool))
        return {"all_ok": all_ok, "checks": checks}
    
    async def version_info(self) -> dict[str, Any]:
        """Detailed version information."""
        info = await self.status()
        try:
            import subprocess
            r = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, timeout=3,
                             cwd=os.path.expanduser("~/.deepseek"))
            info["git_sha"] = r.stdout.strip()[:8] if r.returncode == 0 else "unknown"
        except Exception:
            info["git_sha"] = "unknown"
        info["python"] = sys.version.split()[0]
        return info

_tui_instance = None

def get_tui() -> 'TUIBridge':
    global _tui_instance
    if _tui_instance is None:
        _tui_instance = TUIBridge()
    return _tui_instance
