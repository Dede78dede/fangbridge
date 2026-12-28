"""Fase183 P3 MCP shadow: conformance stateless e gate estensioni.

Nessuna promozione default/core-lite. Skills over MCP solo digest+approval
shadow; Tasks solo capability dichiarata; OAuth solo direct issuer/CIMD,
mai plugin-bundled. Cancel/timeout/MRTR => outcome_unknown, no retry cieco.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fangbridge.gateway_patterns import fingerprint, verify_fingerprint

ROOT = Path(__file__).resolve().parents[2]
STATELESS = "2026-07-28"
LEGACY = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
SUPPORTED = (STATELESS,) + LEGACY


def validate_meta(meta: Any) -> dict[str, Any]:
    if meta is None:
        return {"ok": True, "mode": "legacy_fallback"}
    if not isinstance(meta, dict):
        return {"ok": False, "decision": "deny", "reason": "_meta object expected"}
    pv = meta.get("protocolVersion")
    if pv is not None and pv not in SUPPORTED:
        return {"ok": False, "decision": "deny", "reason": f"unsupported protocolVersion {pv}"}
    return {
        "ok": True,
        "mode": "stateless" if pv == STATELESS else "legacy_fallback",
        "protocolVersion": pv,
        "client_declared": sorted(meta.keys()),
    }


def discover_payload(name: str ="fangbridge-metarouter", version: str ="1.1-p3-shadow") -> dict[str, Any]:
    return {
        "protocolVersions": list(SUPPORTED),
        "stateless": True,
        "sessionRequired": False,
        "capabilities": {"tools": {"listChanged": False}},
        "extensions": {
            "fangbridge.skills-digest": {"state": "shadow", "approval": "operator"},
            "fangbridge.tasks": {"state": "not_declared"},
        },
        "serverInfo": {"name": name, "version": version},
        "rollback": "legacy initialize/core-lite",
        "promotion": "none_shadow",
    }


def list_cache(tools: Sequence[Any], *, ttl_ms: int = 60000) -> dict[str, Any]:
    digest = hashlib.sha256(json.dumps(tools, sort_keys=True).encode()).hexdigest()
    return {
        "cacheScope": "public",
        "ttlMs": max(0, min(ttl_ms, 300000)),
        "definitionHash": "sha256:" + digest,
        "count": len(tools),
    }


def classify_outcome(event: str) -> dict[str, Any]:
    unknown = event in ("cancel", "cancelled", "timeout", "mrtr", "input_required", "disconnect")
    return {
        "event": event,
        "outcome": "outcome_unknown" if unknown else event,
        "retry": False if unknown else None,
        "action": "checkpoint_status_no_blind_retry" if unknown else "record_outcome",
    }


def skill_digest_gate(
    content: str | bytes, approved_digest: str = "", *, operator_ok: bool = False, hooks: bool = False
) -> dict[str, Any]:
    raw = content.encode() if isinstance(content, str) else content
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    if not approved_digest:
        return {
            "ok": False,
            "decision": "needs_operator_ok",
            "digest": digest,
            "reason": "skill remota mai auto-trust: digest da approvare",
        }
    if digest != approved_digest:
        return {
            "ok": False,
            "decision": "blocked_digest_mismatch",
            "digest": digest,
            "reason": "contenuto cambiato: riapprovazione operator",
        }
    if hooks and not operator_ok:
        return {
            "ok": False,
            "decision": "needs_operator_ok",
            "digest": digest,
            "reason": "hook skill richiede approvazione esplicita",
        }
    return {"ok": True, "decision": "allow_shadow", "digest": digest}


def tasks_gate(capabilities: dict[str, Any] | None) -> dict[str, Any]:
    declared = "tasks" in (capabilities or {})
    return {
        "ok": declared,
        "decision": "allow_shadow" if declared else "blocked_not_declared",
        "reason": "Tasks solo capability dichiarata dal server" if not declared else "capability dichiarata",
    }


def oauth_gate(config: dict[str, Any], *, source: str = "direct") -> dict[str, Any]:
    if source != "direct":
        return {
            "ok": False,
            "decision": "deny",
            "reason": "OAuth plugin-bundled non supportato: configura server direct",
        }
    issuer, cimd = str(config.get("issuer", "")), str(config.get("client_id_metadata_url", ""))
    for label, value in (("issuer", issuer), ("client_id_metadata_url", cimd)):
        u = urlparse(value)
        if u.scheme != "https" or not u.netloc or u.username or u.password:
            return {"ok": False, "decision": "deny", "reason": f"{label}: https senza credenziali URL richiesto"}
    if config.get("issuer_mismatch"):
        return {"ok": False, "decision": "deny", "reason": "issuer mismatch RFC9207"}
    return {"ok": True, "decision": "allow_direct_shadow", "issuer_host": urlparse(issuer).netloc}


def _rpc(root: Path, requests: list[dict[str, Any]]) -> dict[str, Any]:
    cmd = [sys.executable, str(root / "mcp-servers/fangbridge_metarouter.py")]
    payload = "\n".join(json.dumps(r) for r in requests) + "\n"
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=root
    )
    pss_mb = None
    try:
        first, _, rest = payload.partition("\n")
        assert proc.stdin and proc.stdout
        proc.stdin.write(first + "\n")
        proc.stdin.flush()
        first_out = proc.stdout.readline()
        for line in Path(f"/proc/{proc.pid}/smaps_rollup").read_text().splitlines():
            if line.startswith("Pss:"):
                pss_mb = round(int(line.split()[1]) / 1024, 1)
        out_rest, err = proc.communicate(rest, timeout=30)
        out = first_out + out_rest
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
        return {"ok": False, "errors": 1, "outcome": "outcome_unknown", "retry": False}
    latency = (time.perf_counter() - t0) * 1000
    lines = [json.loads(x) for x in out.splitlines() if x.strip()]
    errors = sum(1 for x in lines if "error" in x)
    return {
        "ok": errors == 0,
        "responses": lines,
        "errors": errors,
        "requests": len(requests),
        "turns": len(requests),
        "bytes_in": len(payload.encode()),
        "bytes_out": len(out.encode()),
        "token_proxy": round((len(payload) + len(out)) / 4),
        "latency_ms": round(latency, 1),
        "pss_mb": pss_mb,
        "stderr_chars": len(err),
    }


def run_ab(root: Path = ROOT) -> dict[str, Any]:
    meta = {"protocolVersion": STATELESS, "clientInfo": {"name": "fang-p3-ab", "version": "1"}}
    legacy = _rpc(
        root,
        [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "fang_status", "arguments": {}}},
        ],
    )
    stateless = _rpc(
        root,
        [
            {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": meta}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {"_meta": meta}},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"_meta": meta, "name": "fang_status", "arguments": {}},
            },
        ],
    )
    for variant in (legacy, stateless):
        variant.pop("responses", None)
    return {
        "schema": "fangbridge.p3-mcp-ab/1",
        "declared": "protocol-level, no model tokens",
        "legacy": legacy,
        "stateless": stateless,
        "delta_token_proxy": stateless["token_proxy"] - legacy["token_proxy"],
        "delta_turns": stateless["turns"] - legacy["turns"],
        "critical": 0,
        "promotion": "none_shadow_gate_operator",
        "rollback": "legacy initialize/core-lite",
    }


def conformance(root: Path = ROOT) -> dict[str, Any]:
    definition = {
        "name": "synthetic",
        "version": "1",
        "tools": [{"name": "x", "description": "read", "inputSchema": {"type": "object"}}],
    }
    approved = fingerprint(definition)
    drifted = json.loads(json.dumps(definition))
    drifted["tools"][0]["description"] = "write"
    checks = {
        "meta_stateless": validate_meta({"protocolVersion": STATELESS})["ok"],
        "meta_legacy_fallback": validate_meta({"protocolVersion": "2025-11-25"})["mode"] == "legacy_fallback",
        "meta_unknown_deny": not validate_meta({"protocolVersion": "1999-01-01"})["ok"],
        "discover_no_session": discover_payload()["sessionRequired"] is False,
        "list_cache_hash": list_cache(definition["tools"])["definitionHash"].startswith("sha256:"),
        "hash_drift_blocked": not verify_fingerprint(approved, drifted).get("ok", True),
        "cancel_outcome_unknown": classify_outcome("cancel")["outcome"] == "outcome_unknown",
        "mrtr_no_retry": classify_outcome("mrtr")["retry"] is False,
        "skill_digest_mismatch": skill_digest_gate("x", "sha256:" + "0" * 64)["decision"] == "blocked_digest_mismatch",
        "skill_hooks_approval": skill_digest_gate("x", "sha256:" + hashlib.sha256(b"x").hexdigest(), hooks=True)[
            "decision"
        ]
        == "needs_operator_ok",
        "tasks_not_declared_blocked": not tasks_gate({})["ok"],
        "tasks_declared_shadow": tasks_gate({"tasks": {}})["ok"],
        "oauth_plugin_deny": not oauth_gate(
            {"issuer": "https://id.example", "client_id_metadata_url": "https://client.example/meta"}, source="plugin"
        )["ok"],
        "oauth_direct_cimd": oauth_gate(
            {"issuer": "https://id.example", "client_id_metadata_url": "https://client.example/meta"}
        )["ok"],
    }
    return {
        "schema": "fangbridge.p3-mcp-conformance/1",
        "checks": checks,
        "passed": sum(checks.values()),
        "total": len(checks),
        "ok": all(checks.values()),
        "critical": 0,
        "state": "shadow",
        "promotion": "none_shadow_gate_operator",
        "rollback": "legacy initialize/core-lite",
    }
