"""FangBridge System Operations — Consolidated async module.

Consolidates: fangbridge_sentinel.py, fangbridge_predictive.py,
              fangbridge_doctor.py, fangbridge_hands.py
"""
import asyncio, os, time
from typing import Any

class SystemOps:
    """Unified system operations: health, monitoring, backup."""
    
    async def health_check(self) -> dict[str, Any]:
        """System health diagnostic."""
        ram = await self._free_ram()
        return {
            "ts": time.time(),
            "checks": {
                "ram_free_mb": ram,
                "status": "ok" if ram > 800 else "warning"
            }
        }
    
    async def predictive_scan(self) -> dict[str, Any]:
        """Predict resource exhaustion."""
        ram = await self._free_ram()
        disk = await self._free_disk()
        return {
            "ram_free_mb": ram,
            "disk_free_gb": disk,
            "prediction": "stable" if ram > 800 and disk > 1.0 else "risk"
        }
    
    async def _free_ram(self) -> int:
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    if "MemAvailable" in line:
                        return int(line.split()[1]) // 1024
        except Exception: pass
        return 0
    
    async def _free_disk(self) -> float:
        try:
            stat = os.statvfs(os.path.expanduser("~"))
            return (stat.f_bavail * stat.f_frsize) / (1024 * 1024 * 1024)
        except Exception: pass
        return 0.0

# Singleton
_system_ops: SystemOps | None = None

def get_system_ops() -> 'SystemOps':
    global _system_ops
    if _system_ops is None:
        _system_ops = SystemOps()
    return _system_ops
