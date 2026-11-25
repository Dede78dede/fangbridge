# mypy: ignore-errors
"""FangBridge Unified Configuration — Env vars + .env file.

Priority: env var > .env file > default.
All modules use get_config() for consistent access.
"""
import os, json

ENV_PREFIX = "FB_"
DOTENV_PATH = os.path.expanduser("~/.deepseek/.env")

_defaults = {
    "FB_LOG_LEVEL": "INFO",
    "FB_POOL_MAX": "8",
    "FB_ENSEMBLE_SIZE": "2",
    "FB_RAM_MIN_MB": "200",
    "FB_TTL_SECONDS": "300",
    "FB_AUTONOMY_CAP": "50",
    "FB_GEMINI_API_KEY": "",
    "FB_DEEPSEEK_API_KEY": "",
    "FB_OPENROUTER_API_KEY": "",
}

_config_cache = None

def _load() -> dict[str, str]:
    """Load config from .env file + env vars."""
    config = dict(_defaults)
    # Load .env file
    if os.path.exists(DOTENV_PATH):
        with open(DOTENV_PATH) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    config[k.strip()] = v.strip()
    # Env vars override everything
    for k in os.environ:
        if k.startswith(ENV_PREFIX):
            config[k] = os.environ[k]
    return config

def get_config() -> dict[str, str]:
    global _config_cache
    if _config_cache is None:
        _config_cache = _load()
    return _config_cache

def get(key: str, default: str = "") -> str:
    return get_config().get(key, default)

def get_int(key: str, default: int = 0) -> int:
    try:
        return int(get_config().get(key, str(default)))
    except Exception:
        return default

def validate() -> dict[str, bool]:
    """Validate required keys are present."""
    c = get_config()
    return {
        "gemini_api_key": bool(c.get("FB_GEMINI_API_KEY")),
        "deepseek_api_key": bool(c.get("FB_DEEPSEEK_API_KEY")),
        "openrouter_api_key": bool(c.get("FB_OPENROUTER_API_KEY")),
        "ram_min_configured": get_int("FB_RAM_MIN_MB") > 0,
    }
