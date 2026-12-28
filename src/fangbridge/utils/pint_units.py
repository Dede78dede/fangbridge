"""FangBridge Unit-Aware Resource Limits — pint integration.

All resource thresholds use pint Quantity for dimensional safety.
Prevents silent errors like comparing MB to bytes or hours to seconds.
"""
from typing import Any, Final

import pint

ureg: Any = pint.UnitRegistry()  # type: ignore[no-untyped-def]

# RAM thresholds
RAM_SURVIVAL: Final = 400 * ureg.MB      # Below this → SURVIVAL mode
RAM_ECONOMY: Final = 800 * ureg.MB       # Below this → ECONOMY mode
RAM_BALANCED: Final = 1500 * ureg.MB     # Below this → BALANCED mode

# Disk thresholds
DISK_WARN: Final = 1.0 * ureg.GB         # Warn when free disk < 1 GB
DISK_CRITICAL: Final = 0.5 * ureg.GB     # Critical when < 500 MB

# Token quotas
TOKEN_QUOTA_DAILY: Final = 500 * ureg.dimensionless  # Free tier daily limit

# Cache and log
CACHE_TTL: Final = 1800 * ureg.second    # Cache TTL: 30 minutes
LOG_ROTATION: Final = 50 * ureg.MB       # Log rotation threshold
LOG_KEEP: Final = 5 * ureg.dimensionless # Number of rotated logs

def convert_to_mb(value: Any) -> float:
    """Convert a quantity/string like '2 GB' or '500 MB' to megabytes (float)."""
    q = ureg.Quantity(value) if isinstance(value, str) else value
    return float(q.to(ureg.MB).magnitude)

def free_ram() -> Any:
    """Get available RAM as pint Quantity."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if "MemAvailable" in line:
                    kb = int(line.split()[1])
                    return kb * ureg.kB
    except Exception: pass
    return 0 * ureg.MB

def check_ram_threshold(free_ram_q: Any) -> str:
    """Check RAM against thresholds. Returns state name."""
    if free_ram_q < RAM_SURVIVAL:
        return "SURVIVAL"
    elif free_ram_q < RAM_ECONOMY:
        return "ECONOMY"
    elif free_ram_q < RAM_BALANCED:
        return "BALANCED"
    return "NORMAL"

def get_thresholds() -> dict[str, str]:
    """Return all thresholds with units for documentation."""
    return {
        "ram_survival": str(RAM_SURVIVAL),
        "ram_economy": str(RAM_ECONOMY),
        "ram_balanced": str(RAM_BALANCED),
        "disk_warn": str(DISK_WARN),
        "disk_critical": str(DISK_CRITICAL),
        "token_quota_daily": str(TOKEN_QUOTA_DAILY),
        "cache_ttl": str(CACHE_TTL),
        "log_rotation": str(LOG_ROTATION),
    }
