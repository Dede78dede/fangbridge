#!/usr/bin/env python3
"""FangBridge Fix A — message_submit steering hook for CodeWhale.

Receives JSON on stdin (CodeWhale message_submit payload), runs the cheap
local precompute (translation, memory, health, errors — zero LLM calls,
zero network), and rewrites the submitted text by appending a compact
results block. The model sees FangBridge results in the same turn without
calling any tool.

Steering contract (per CodeWhale docs/HOOKS.md):
  - exit 0 + {"text": "..."} on stdout  -> text replaced
  - exit 0 + empty stdout               -> text unchanged
  - any failure path exits 0 with empty stdout (never blocks the user)
"""
import json, os, subprocess, sys

try:
    sys.path.insert(0, os.path.expanduser("~/.deepseek/mcp-servers"))
    import fangbridge_secrets  # noqa: F401 — carica secrets.env per i subprocess
except Exception:
    pass

PRECOMPUTE = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_precompute.py")
OUT = os.path.expanduser("~/.deepseek/data/fangbridge_precomputed.json")


def render_block(data: dict) -> str:
    """Build the compact injection block from precompute results."""
    lines = []
    intents = data.get("intents") or []
    if intents:
        lines.append(f"[FangBridge: intent {','.join(intents)}]")

    memory = data.get("memory") or []
    if memory:
        lines.append("[FangBridge: memoria correlata]")
        for m in memory[:3]:
            lines.append("  - " + str(m)[:140])

    translation = data.get("translation") or {}
    translated = translation.get("translation")
    if translated:
        if isinstance(translated, dict):
            tr_text = translated.get("translated") or str(translated)[:120]
            orig = translated.get("original") or ""
        else:
            tr_text = str(translated)[:140]
            orig = ""
        lines.append(f"[FangBridge: traduzione] {str(orig)[:60]} -> {str(tr_text)[:140]}")

    health = data.get("health") or {}
    failing = health.get("failing") or []
    if failing:
        lines.append(f"[FangBridge: server degradati: {', '.join(failing[:3])}]")

    errors = data.get("errors") or []
    if errors:
        e = errors[0]
        lines.append(f"[FangBridge: ultimo errore] {e.get('server','?')}: {e.get('category','?')}")

    if not lines:
        return ""
    return "\n".join(lines)


def ram_warning():
    """Watchdog RAM: legge MemAvailable da /proc/meminfo. Warning se < 300 MB."""
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable"):
                    mb = int(line.split()[1]) // 1024
                    if mb < 300:
                        return "[FangBridge: RAM bassa: %d MB disponibili]" % mb
                    return ""
    except Exception:
        return ""
    return ""


def main():
    # Read CodeWhale payload from stdin
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)  # unreadable stdin -> leave message unchanged

    text = (payload or {}).get("text", "")
    if not text or len(text) < 4:
        sys.exit(0)  # too short -> unchanged

    # 1. Run cheap local precompute (bounded)
    try:
        subprocess.run(
            ["python3", PRECOMPUTE, text],
            capture_output=True, timeout=12,
        )
    except Exception:
        sys.exit(0)  # precompute failed -> unchanged

    # 2. Read results
    block = ""
    try:
        with open(OUT) as f:
            block = render_block(json.load(f))
    except Exception:
        pass

    # 2b. Watchdog RAM (indipendente dal precompute)
    ram = ram_warning()

    if not block and not ram:
        sys.exit(0)  # nothing useful -> unchanged

    if ram:
        block = (ram + "\n" + block) if block else ram

    # 3. Steering rewrite: append the block to the user text
    new_text = text + "\n\n" + block
    print(json.dumps({"text": new_text}))
    sys.exit(0)


if __name__ == "__main__":
    main()
