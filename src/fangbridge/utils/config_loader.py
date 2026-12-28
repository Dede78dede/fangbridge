"""FangBridge Centralized Config — YAML + env override.

Loads data/fangbridge.yaml at startup. Environment variables
with FB_ prefix override YAML values.

Usage:
    from fangbridge.utils.config_loader import cfg
    port = cfg.get("webui.port", 8080)
"""
from __future__ import annotations

import os
from typing import Any

import yaml

CONFIG_PATH = os.path.expanduser("~/.deepseek/data/fangbridge.yaml")
_env_loaded = False

# Defaults (used if YAML file missing)
DEFAULTS: dict[str, Any] = {
    "webui.host": "127.0.0.1",  # Fase28 loopback; override FB_WEBUI_HOST / yaml
    "webui.port": 8080,
    "webui.sse_interval_sec": 5,
    "cache.threshold": 0.92,
    "cache.max_entries": 1000,
    "cache.ttl_hours": 24,
    "memory_tiers.l1_extract_every": 5,
    "memory_tiers.l2_summarize_every": 20,
    "memory_tiers.l3_profile_every": 50,
    "compaction.keep_last": 3,
    "compaction.max_summary_tokens": 200,
    "sync.interval_sec": 5,
    "sync.mode": "file",
    "llm.default_provider": "auto",
    "logging.level": "INFO",
    "logging.format": "json",
    "logging.max_size_mb": 50,
    "logging.max_files": 5,
    "debug.enabled": False,
    "debug.trace_mcp_calls": False,
    "debug.trace_llm_calls": False,
    "debug.log_sql": False,
}


class Config:
    """Lazy-loaded YAML config with env override."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._loaded = False

    def _load(self) -> None:
        """Load YAML file, merge with env overrides."""
        if self._loaded:
            return
        self._loaded = True

        # Load YAML
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH) as f:
                    raw = yaml.safe_load(f) or {}
                self._flatten(raw)
            except Exception:
                pass

        # Override with FB_* env vars
        for key, value in os.environ.items():
            if key.startswith("FB_"):
                flat_key = key[3:].lower().replace("__", ".").replace("_", ".")
                self._data[flat_key] = self._cast(value)

        # Inject into module-level constants
        self._inject()

    def _flatten(self, data: dict[str, Any], prefix: str = "") -> None:
        """Flatten nested dict into dot-notation keys."""
        for key, value in data.items():
            full_key = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                self._flatten(value, full_key)
            else:
                self._data[full_key] = value

    def _cast(self, value: str) -> Any:
        """Cast string env var to appropriate type."""
        if value.lower() in ("true", "yes", "1"):
            return True
        if value.lower() in ("false", "no", "0"):
            return False
        try:
            return int(value)
        except ValueError:
            pass
        try:
            return float(value)
        except ValueError:
            pass
        return value

    def get(self, key: str, default: Any = None) -> Any:
        """Get config value by dot-notation key. Falls back to DEFAULTS."""
        self._load()
        return self._data.get(key, DEFAULTS.get(key, default))

    def all(self) -> dict[str, Any]:
        """Return all config values."""
        self._load()
        return {**DEFAULTS, **self._data}

    def _inject(self) -> None:
        """Inject config into module-level constants in other modules."""
        try:
            # WebUI port
            import fangbridge.webui.server as ws
            ws.__dict__["CONFIG_PORT"] = self.get("webui.port", 8080)  # type: ignore[attr-defined]
        except Exception:
            pass

        try:
            # Cache settings
            import fangbridge.core.semantic_cache as sc
            sc.SIMILARITY_THRESHOLD = self.get("cache.threshold", 0.92)
            sc.MAX_CACHE_SIZE = self.get("cache.max_entries", 1000)
            sc.CACHE_TTL_HOURS = self.get("cache.ttl_hours", 24)
        except Exception:
            pass

        try:
            # Memory tiers
            import fangbridge.core.memory_tiers as mt
            mt.L1_EXTRACT_INTERVAL = self.get("memory_tiers.l1_extract_every", 5)
            mt.L2_SUMMARIZE_INTERVAL = self.get("memory_tiers.l2_summarize_every", 20)
            mt.L3_PROFILE_INTERVAL = self.get("memory_tiers.l3_profile_every", 50)
        except Exception:
            pass

        try:
            # Sync
            import fangbridge.core.memory_sync as ms
            ms.SYNC_INTERVAL_SEC = self.get("sync.interval_sec", 5)
        except Exception:
            pass

        # Debug mode
        if self.get("debug.enabled", False):
            from fangbridge.utils.fang_log import get_logger
            get_logger("config-loader").debug("debug_mode_enabled")  # Fase 37


# Singleton
_cfg: Config | None = None


def get_config() -> Config:
    global _cfg
    if _cfg is None:
        _cfg = Config()
    return _cfg


# Auto-load on import
cfg = get_config()
