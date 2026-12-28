#!/usr/bin/env python3
"""FangBridge Error Bridge — observer hook per on_error.

Gli errori del TUI (transport, capacity, auth, tool failure) vengono
classificati dal FangBridge Error Analyzer e registrati in errors.jsonl.
Questo hook avrebbe catturato da solo il 400 reasoning_content.

Observer: stdout ignorato, exit 0 sempre (fail-open).
"""
import json
import os
import sys

MCP_SERVERS = os.path.expanduser("~/.deepseek/mcp-servers")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)

    err_text = str(payload.get("message") or payload.get("error") or "")
    if not err_text:
        sys.exit(0)

    try:
        sys.path.insert(0, MCP_SERVERS)
        from fangbridge_error_analyzer import analyze_failure
        analyze_failure(
            server=payload.get("server") or payload.get("source", "tui"),
            tool=payload.get("tool") or payload.get("context", ""),
            error_text=err_text,
        )
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
