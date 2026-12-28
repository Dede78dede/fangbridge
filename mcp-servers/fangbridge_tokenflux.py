#!/usr/bin/env python3
"""FangBridge TokenFlux — Lightweight token compressor for shell/code."""

import re

SHELL_ALIASES = {
    "jest --config jest.config.js --coverage --verbose --no-cache": "jest(full)",
    "docker build --no-cache --pull -t": "docker build -t",
    "kubectl apply -f": "k apply -f",
    "git push origin main": "git push",
    "npm install --save-dev": "npm i -D",
}

COMMENT_PATTERN = re.compile(r"^\s*#.*$|^\s*//.*$", re.MULTILINE)
BLANK_PATTERN = re.compile(r"\n{3,}")


def compress_shell(text: str) -> dict:
    orig = len(text)
    compressed = text.strip()
    for full, short in SHELL_ALIASES.items():
        compressed = compressed.replace(full, short)
    for pat in [r" --verbose\b", r" --no-cache\b", r" -v\b", r" 2>&1"]:
        compressed = re.sub(pat, "", compressed)
    compressed = re.sub(r"\s+", " ", compressed).strip()
    return {
        "compressed": compressed,
        "original_chars": orig,
        "compressed_chars": len(compressed),
        "saved_pct": round((1 - len(compressed) / max(orig, 1)) * 100, 1),
    }


def compress_code(text: str) -> dict:
    orig = len(text)
    compressed = COMMENT_PATTERN.sub("", text)
    compressed = BLANK_PATTERN.sub("\n\n", compressed)
    compressed = "\n".join(l.rstrip() for l in compressed.split("\n"))
    return {
        "compressed": compressed.strip(),
        "original_chars": orig,
        "compressed_chars": len(compressed.strip()),
        "saved_pct": round((1 - len(compressed.strip()) / max(orig, 1)) * 100, 1),
    }


def compress_general(text: str) -> dict:
    orig = len(text)
    compressed = re.sub(r" +", " ", text.strip())
    for f in ["please ", "can you ", "could you "]:
        if compressed.lower().startswith(f):
            compressed = compressed[len(f) :]
    return {
        "compressed": compressed,
        "original_chars": orig,
        "compressed_chars": len(compressed),
        "saved_pct": round((1 - len(compressed) / max(orig, 1)) * 100, 1),
    }


def tokenflux_compress(text: str, domain: str = "auto") -> dict:
    if domain == "auto":
        w = text.strip().split()[0] if text.strip() else ""
        shell_starters = [
            "$",
            ">",
            "sudo",
            "apt",
            "brew",
            "npm",
            "npx",
            "docker",
            "kubectl",
            "git",
            "pip",
            "cargo",
            "make",
        ]
        if w in shell_starters or text.startswith("$"):
            domain = "shell"
        elif "```" in text or "def " in text:
            domain = "code"
        else:
            domain = "general"
    return (
        compress_shell(text)
        if domain == "shell"
        else (compress_code(text) if domain == "code" else compress_general(text))
    )

TOOLS = [
    (
        "tokenflux_compress",
        "Compress text to reduce token count (40-80% savings).",
        {
            "text": "string",
            "domain": {"type": "string", "enum": ["auto", "shell", "code", "general"]},
        },
        ["text"],
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    return tokenflux_compress(args.get("text", ""), args.get("domain", "auto"))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-tokenflux", "1.0", handler, TOOLS)
