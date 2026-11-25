"""
FangBridge Unified Config — Single entry point for all configuration.

Merges:
  1. data/fangbridge.yaml (YAML, app settings)
  2. .env (API keys, secrets)
  3. config.toml (DeepSeek TUI settings)

Usage:
    from fangbridge.config import cfg
    port = cfg.get("webui.port", 8080)
    api_keys = cfg.keys_status()  # Which providers have keys
    cfg.validate()  # Check for missing required values
"""

import os, sys, json
from typing import Any

BASE = os.path.expanduser("~/.deepseek")
YAML_PATH = os.path.join(BASE, "data/fangbridge.yaml")
ENV_PATH = os.path.join(BASE, ".env")
TOML_PATH = os.path.join(BASE, "config.toml")

# Required API keys for each provider
REQUIRED_KEYS = {
    "gemini": "GEMINI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "openai": "OPENAI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "nvidia": "NVIDIA_API_KEY",
    "groq": "GROQ_API_KEY",
    "together": "TOGETHER_API_KEY",
    "cerebras": "CEREBRAS_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "phi4": None,  # Free, no key needed
}

# Ports and services to check at startup
EXPECTED_SERVICES = {
    "webui": {"port": 8080, "host": "0.0.0.0"},
    "tui_bridge": {"port": 4203, "host": "localhost"},
    "engram": {"port": 7437, "host": "localhost"},
    "openfang": {"port": 50051, "host": "127.0.0.1"},
}

class UnifiedConfig:
    """Single config surface for all FangBridge settings."""
    
    def __init__(self):
        self._yaml: dict[str, Any] = {}
        self._env: dict[str, str] = {}
        self._toml: dict[str, Any] = {}
        self._loaded = False
        self._issues: list[str] = []
    
    def load(self) -> "UnifiedConfig":
        """Load all config sources."""
        if self._loaded:
            return self
        
        # 1. YAML
        try:
            import yaml
            if os.path.exists(YAML_PATH):
                with open(YAML_PATH) as f:
                    flat = {}
                    raw = yaml.safe_load(f) or {}
                    self._flatten(raw, "", flat)
                    self._yaml = flat
        except ImportError:
            self._issues.append("yaml module not installed — YAML config skipped")
        except Exception as e:
            self._issues.append(f"YAML load error: {e}")
        
        # 2. .env
        if os.path.exists(ENV_PATH):
            with open(ENV_PATH) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        self._env[k.strip()] = v.strip().strip('"').strip("'")
        
        # 3. Merged env vars from process
        for k, v in os.environ.items():
            if k.endswith("_API_KEY") or k.startswith("FB_"):
                self._env[k] = v
        
        self._loaded = True
        return self
    
    def _flatten(self, d: dict, prefix: str, out: dict) -> None:
        for k, v in d.items():
            key = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                self._flatten(v, key, out)
            else:
                out[key] = v
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get config value, checking YAML first, then env FB_ prefix override."""
        self.load()
        # Env override (FB_WEBUI__PORT → webui.port)
        env_key = "FB_" + key.replace(".", "__").upper()
        if env_key in self._env:
            val = self._env[env_key]
            # Type coercion
            if isinstance(self._yaml.get(key), bool):
                return val.lower() in ("true", "1", "yes")
            if isinstance(self._yaml.get(key), int):
                try: return int(val)
                except: return val
            return val
        # YAML value
        if key in self._yaml:
            return self._yaml[key]
        return default
    
    def keys_status(self) -> dict[str, dict[str, Any]]:
        """Status of all API keys."""
        self.load()
        status = {}
        for provider, env_var in REQUIRED_KEYS.items():
            if env_var is None:
                status[provider] = {"has_key": True, "free": True, "reason": "free tier"}
            else:
                has = bool(self._env.get(env_var, ""))
                key_val = self._env.get(env_var, "")
                status[provider] = {
                    "has_key": has,
                    "free": provider in ("gemini", "nvidia", "phi4"),
                    "key_preview": key_val[:8] + "..." if has and len(key_val) > 8 else "missing"
                }
        return status
    
    def validate(self) -> dict[str, Any]:
        """Validate configuration and return issues."""
        self.load()
        issues = list(self._issues)
        
        # Check required config files
        if not os.path.exists(YAML_PATH):
            issues.append(f"YAML config missing: {YAML_PATH}")
        
        # Check API keys for non-free providers
        for provider, env_var in REQUIRED_KEYS.items():
            if env_var and not self._env.get(env_var):
                issues.append(f"Missing API key: {env_var}")
        
        return {
            "valid": len([i for i in issues if "Missing" in i or "error" in i.lower()]) == 0,
            "issues": issues,
            "keys": self.keys_status(),
            "sources": {
                "yaml": os.path.exists(YAML_PATH),
                "env": os.path.exists(ENV_PATH),
                "toml": os.path.exists(TOML_PATH),
            }
        }
    
    def status_dict(self) -> dict[str, Any]:
        """Full status for API /api/config/status."""
        return {
            "valid": self.validate()["valid"],
            "keys": self.keys_status(),
            "services": EXPECTED_SERVICES,
            "paths": {
                "yaml": YAML_PATH, "env": ENV_PATH, "toml": TOML_PATH,
                "base": BASE
            }
        }


# Singleton
_cfg: UnifiedConfig | None = None

def get_unified_config() -> UnifiedConfig:
    global _cfg
    if _cfg is None:
        _cfg = UnifiedConfig().load()
    return _cfg

# For backward compat
cfg = property(lambda self: get_unified_config())
