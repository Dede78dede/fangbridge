"""FangBridge Gateway — Async LLM router.

Consolidates: llm_gateway.py (call, route, ensemble, provider management)
Uses asyncio for non-blocking HTTP calls to LLM providers.
"""
import asyncio
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

# ── Friendly errors (v7.4.0) ──
ERROR_FRIENDLY = {
    429: "API quota esaurita. Riprova tra qualche minuto o usa un altro provider.",
    401: "API key non valida. Controlla la chiave in Impostazioni.",
    403: "Accesso negato. Verifica i permessi della API key.",
    500: "Errore interno del provider. Riprova più tardi.",
    "timeout": "Timeout del provider. Prova con una richiesta più breve.",
    "connection": "Impossibile connettersi. Controlla la connessione internet.",
}

def friendly_error(raw_error: str) -> str:
    """Map raw HTTP errors to Italian user-friendly messages."""
    for code, msg in ERROR_FRIENDLY.items():
        if str(code) in raw_error:
            return msg
    return raw_error[:200]


class LLMGateway:
    """Async gateway with free-first routing."""

    PROVIDERS = [
        {"name": "gemini", "free": True, "quota": 500, "url": "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"},
        {"name": "nvidia", "free": True, "quota": 5000, "url": "https://integrate.api.nvidia.com/v1/chat/completions"},
        {"name": "deepseek", "free": False, "quota": float("inf"), "url": "https://api.deepseek.com/v1/chat/completions"},
    ]

    def __init__(self) -> None:
        self._failures: dict[str, int] = {}
        self._cooldowns: dict[str, float] = {}
        self._usage: dict[str, int] = {}

    async def call(self, prompt: str, provider: str = "auto") -> dict[str, Any] | None:
        """Async LLM call with auto-routing + semantic cache."""
        if not self.PROVIDERS:
            return {"error": "No LLM providers configured"}
        # Circuit breaker check (v7.4.0)
        if provider == "auto":
            provider = self._best_free()
        try:
            from fangbridge.resilience.defense import get_breaker
            breaker = get_breaker()
            breaker.check(f"gateway:{provider}", True)  # Pre-check
        except Exception:
            pass

        # Check semantic cache first
        try:
            from fangbridge.core.semantic_cache import get_cache
            cache = get_cache()
            cached = cache.get(prompt)
            if cached:
                return {"text": cached, "cached": True, "provider": "cache"}
        except Exception:
            pass  # Cache miss or error — fall through to LLM

        if provider == "auto":
            provider = self._best_free()

                # Load from environment or .env file
        api_key = os.environ.get(f"{provider.upper()}_API_KEY", "")
        if not api_key:
            env_file = os.path.expanduser("~/.deepseek/.env")
            if os.path.exists(env_file):
                with open(env_file) as ef:
                    for line in ef:
                        line = line.strip()
                        if line.startswith(f"{provider.upper()}_API_KEY="):
                            api_key = line.split("=", 1)[1].strip()
                            break
        if not api_key:
            return {"error": f"No API key for {provider}"}

        # Use asyncio to run blocking HTTP in thread pool
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, self._sync_call, provider, prompt, api_key)
        return result

    def _sync_call(self, provider: str, prompt: str, api_key: str) -> dict[str, Any] | None:
        """Synchronous HTTP call (runs in thread pool)."""
        provider_cfg: dict[str, Any] = next((p for p in self.PROVIDERS if p["name"] == provider), self.PROVIDERS[-1])  # type: ignore[assignment]  # next() returns object
        try:
            # Format varies by provider
            if "googleapis" in provider_cfg["url"]:  # Gemini
                data = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
            else:  # OpenAI-compatible (NVIDIA, DeepSeek)
                data = json.dumps({
                    "model": provider,
                    "messages": [{"role": "user", "content": prompt}]
                }).encode()
            req = urllib.request.Request(
                f"{provider_cfg['url']}?key={api_key}",
                data=data,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:  # nosec B310
                body = json.loads(resp.read())
                if "googleapis" in provider_cfg["url"]:  # Gemini format
                    text = body.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                else:  # OpenAI format
                    text = body.get("choices", [{}])[0].get("message", {}).get("content", "")
                # Store in semantic cache
                try:
                    from fangbridge.core.semantic_cache import get_cache
                    get_cache().set(prompt, text)
                except Exception:
                    pass
                return {"text": text, "provider": provider}
        except Exception as e:
            self._failures[provider] = int(self._failures.get(provider, 0)) + 1
            return {"error": str(e), "provider": provider}

    def _best_free(self) -> str:
        """Return best available free provider."""
        for p in self.PROVIDERS:
            p_typed: dict[str, Any] = p  # type: ignore[assignment]  # cast to typed dict
            cooldown: float = float(self._cooldowns.get(p_typed["name"], 0))
            if p["free"] and cooldown < time.time():
                return str(p["name"])
        return "deepseek"  # Paid fallback

    # ── Auto-fallback logic (v7.3.0) ──
    FALLBACK_ORDER = ["gemini", "deepseek", "openai", "phi4"]

    async def _try_providers(self, prompt: str, providers: list[str]) -> dict[str, Any] | None:
        """Try providers in order, return first successful result."""
        last_error = None
        for prov in providers:
            try:
                result = await self._call_provider(prompt, prov)
                if result and "error" not in result:
                    return result
                last_error = result.get("error") if result else "No response"
            except Exception as e:
                last_error = str(e)
        return {"error": f"All providers failed. Last error: {last_error}", "provider": "none"}

    async def _call_provider(self, prompt: str, provider: str) -> dict[str, Any] | None:
        """Call a specific provider."""
        return await self.call(prompt, provider=provider)

    async def call_with_fallback(self, prompt: str) -> dict[str, Any] | None:
        """Call with auto-fallback across all providers."""
        best = self._best_free()
        if best != "deepseek":
            result = await self.call(prompt, provider=best)
            if result and "error" not in result:
                return result
        return await self._try_providers(prompt, self.FALLBACK_ORDER)

# Singleton
_gateway: LLMGateway | None = None

def get_gateway() -> LLMGateway:
    global _gateway
    if _gateway is None:
        _gateway = LLMGateway()
    return _gateway

def llm_gateway_call(prompt: str, provider: str = "auto") -> str:
    """Synchronous typed wrapper over LLMGateway.call (Fase 28).

    Used by sync callers (memory_tiers._llm_extract). Returns response
    text; raises RuntimeError on provider error so callers can fall back.
    Secrets are resolved inside LLMGateway (env / secrets symlink),
    never passed through this API.
    """
    import concurrent.futures

    async def _run() -> dict[str, Any] | None:
        return await get_gateway().call(prompt, provider=provider)

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        result = asyncio.run(_run())
    else:
        # Called from async context: run in a worker thread with own loop.
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
            result = ex.submit(lambda: asyncio.run(_run())).result()
    if not result or "error" in result:
        raise RuntimeError(str((result or {}).get("error", "no response")))
    return str(result.get("text", ""))
