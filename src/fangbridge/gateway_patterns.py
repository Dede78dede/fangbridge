"""Fase180 — pattern gateway locali, nessun gateway residente.

Atlas resta mappa, broker/meta-router porta, executor braccio. Qui:
fingerprint definizioni/rug-pull fail-closed, profili dichiarativi,
registry/bundle quarantine offline, audit privacy-safe e piano di
isolamento selettivo. Nessun download, esecuzione backend, secondo
vault o promozione automatica.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DATA_RANK = {"public": 0, "internal": 1, "secret": 2}
POISON_PATTERNS = (
    r"ignore (all )?(previous|prior) instructions",
    r"system prompt", r"exfiltrate", r"send (the )?(secret|token|password)",
    r"do not tell (the )?user", r"override (the )?(policy|instructions)",
)
SECRET_KEY = re.compile(r"(api[_-]?key|token|secret|password|credential|authorization)", re.I)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _tool_definition(tool: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": str(tool.get("name", "")),
        "title": tool.get("title", ""),
        "description": tool.get("description", ""),
        "inputSchema": tool.get("inputSchema", tool.get("input_schema", {})),
        "outputSchema": tool.get("outputSchema", tool.get("output_schema", {})),
        "annotations": tool.get("annotations", {}),
    }


def fingerprint(definition: dict[str, Any]) -> dict[str, Any]:
    """Hash stabile di server/tool; descrizioni sono dati, non istruzioni."""
    tools = [_tool_definition(t) for t in definition.get("tools", [])
             if isinstance(t, dict)]
    tools.sort(key=lambda t: t["name"])
    normalized = {
        "server": str(definition.get("server", definition.get("name", ""))),
        "version": definition.get("version", ""),
        "package_digest": definition.get("package_digest",
                                         definition.get("digest", "")),
        "tools": tools,
    }
    return {"schema": "fangbridge.definition-fingerprint/1",
            "server": normalized["server"],
            "definition_hash": _sha(normalized),
            "tool_hashes": {t["name"]: _sha(t) for t in tools},
            "tool_count": len(tools), "version": normalized["version"],
            "package_digest": normalized["package_digest"]}


def verify_fingerprint(approved: dict[str, Any],
                       observed_definition: dict[str, Any]) -> dict[str, Any]:
    observed = fingerprint(observed_definition)
    old, new = approved.get("tool_hashes", {}), observed["tool_hashes"]
    diff = {"added_tools": sorted(set(new) - set(old)),
            "removed_tools": sorted(set(old) - set(new)),
            "changed_tools": sorted(k for k in set(old) & set(new)
                                    if old[k] != new[k]),
            "version_changed": approved.get("version") != observed["version"],
            "digest_changed": approved.get("package_digest") !=
            observed["package_digest"]}
    changed = approved.get("definition_hash") != observed["definition_hash"]
    return {"ok": not changed, "state": "blocked_rugpull" if changed else "approved",
            "fail_closed": changed, "requires_operator_reapproval": changed,
            "approved_hash": approved.get("definition_hash"),
            "observed_hash": observed["definition_hash"], "diff": diff,
            "observed": observed}


def approve_fingerprint(definition: dict[str, Any], *, operator_ok: bool,
                        state_path: Path | str | None = None) -> dict[str, Any]:
    if not operator_ok:
        return {"ok": False, "state": "blocked_gate",
                "denial_reason": "riapprovazione operator richiesta"}
    record = fingerprint(definition)
    record.update({"approved_at": int(time.time()), "approved_by": "operator",
                   "last_seen_hash": record["definition_hash"]})
    if state_path:
        path = Path(state_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(path.parent, 0o700)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(path)
        os.chmod(path, 0o600)
        record["state_path"] = str(path)
    return {"ok": True, "state": "approved", **record}


def _catalog(root: Path) -> dict[str, dict[str, Any]]:
    data = json.loads((root / "config/tool-catalog.json").read_text())
    return {e["id"]: e for e in data["entries"]}


def validate_profile(profile: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:  # noqa: C901
    catalog, findings = _catalog(root), []
    ids = profile.get("capability_ids", [])
    if not isinstance(ids, list) or not ids:
        findings.append("capability_ids vuoto")
        ids = []
    if len(ids) != len(set(ids)):
        findings.append("capability_ids duplicati")
    max_class = str(profile.get("data_class_max", "public"))
    if max_class not in DATA_RANK:
        findings.append("data_class_max non valida")
        max_class = "public"
    ram = schema = 0
    for cid in ids:
        entry = catalog.get(str(cid))
        if entry is None:
            findings.append(f"{cid}: fuori catalogo")
            continue
        if entry.get("state") in ("blocked", "excluded"):
            findings.append(f"{cid}: {entry['state']} vietato in profilo")
        classes = entry.get("data_classes", ["public"])
        if max_class == "secret" or not any(
                DATA_RANK.get(c, 99) <= DATA_RANK[max_class] for c in classes):
            findings.append(f"{cid}: data-class incompatibile")
        if entry.get("web_egress") and max_class != "public":
            findings.append(f"{cid}: web egress solo PUBLIC")
        ram += int(entry.get("ram_mb") or 0)
        schema += int(entry.get("schema_tokens") or 0)
    budgets = profile.get("budgets", {})
    if ram > int(budgets.get("ram_mb", 700)):
        findings.append(f"RAM {ram} oltre budget")
    if schema > int(budgets.get("schema_tokens", 700)):
        findings.append(f"schema {schema} oltre budget")
    if profile.get("scope", "task") not in ("task", "session"):
        findings.append("scope non valido")
    if profile.get("rollback") != "core-lite":
        findings.append("rollback deve essere core-lite")
    if profile.get("activation") != "operator_explicit":
        findings.append("attivazione deve essere operator_explicit")
    return {"ok": not findings, "id": profile.get("id"), "findings": findings,
            "ram_mb_total": ram, "schema_tokens_total": schema,
            "profile_hash": _sha(profile), "promotion": "never_automatic"}


def load_profiles(root: Path = ROOT) -> dict[str, Any]:
    data = json.loads((root / "config/gateway-profiles.json").read_text())
    return {"schema": data.get("schema"), "profiles": [
        {**p, "validation": validate_profile(p, root)}
        for p in data.get("profiles", [])]}


def _scan_text(value: Any, path: str = "") -> list[dict[str, str]]:
    flags: list[dict[str, str]] = []
    if isinstance(value, dict):
        for k, v in value.items():
            if SECRET_KEY.search(str(k)):
                flags.append({"path": f"{path}.{k}", "flag": "secret_field_name"})
            flags += _scan_text(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            flags += _scan_text(v, f"{path}[{i}]")
    elif isinstance(value, str):
        for pattern in POISON_PATTERNS:
            if re.search(pattern, value, re.I):
                flags.append({"path": path, "flag": "poisoning_pattern"})
    return flags


def quarantine_candidate(manifest: dict[str, Any]) -> dict[str, Any]:
    """Candidate card offline: mai download/esecuzione/installazione."""
    server = manifest.get("server", manifest)
    if not isinstance(server, dict):
        server = {}
    remotes = []
    for remote in server.get("remotes", []) if isinstance(server.get("remotes"), list) else []:
        if isinstance(remote, dict):
            url = str(remote.get("url", ""))
            remotes.append({"type": remote.get("type", ""),
                            "host": urlparse(url).hostname or "",
                            "scheme": urlparse(url).scheme})
    packages = []
    for pkg in server.get("packages", []) if isinstance(server.get("packages"), list) else []:
        if isinstance(pkg, dict):
            packages.append({k: pkg.get(k, "") for k in
                             ("registryType", "identifier", "version",
                              "fileSha256", "digest")})
    flags = _scan_text(manifest)
    missing = [k for k in ("name", "version") if not server.get(k)]
    if not (server.get("license") or manifest.get("license")):
        missing.append("license")
    if not any(p.get("fileSha256") or p.get("digest") for p in packages):
        missing.append("package_digest")
    return {"ok": True, "state": "quarantine", "executed": False,
            "downloaded": False, "installed": False,
            "candidate": {
                "id": str(server.get("name", "unknown")),
                "version": server.get("version", ""),
                "description_hash": _sha(server.get("description", "")),
                "license": server.get("license", manifest.get("license", "")),
                "provenance": manifest.get("provenance", "local_manifest_only"),
                "remotes": remotes, "packages": packages,
                "data_class_max": "public", "trust": "untrusted_candidate"},
            "scan_flags": flags, "missing_evidence": missing,
            "gate": "operator: provenance/licenza/digest/scan/RAM/schema prima shadow",
            "next_state": "shadow_only_after_operator_gate"}


def audit_event(event: dict[str, Any], *, audit_path: Path | str | None = None
                ) -> dict[str, Any]:
    """Audit metadati/hash soltanto; payload e segreti mai persistiti."""
    record = {
        "ts": int(time.time()), "principal": str(event.get("principal", "operator")),
        "delegation": str(event.get("delegation", "explicit")),
        "canonical_target": str(event.get("canonical_target", "")),
        "policy_decision": str(event.get("policy_decision", "deny")),
        "denial_reason": str(event.get("denial_reason", ""))[:240],
        "definition_hash": str(event.get("definition_hash", "")),
        "backend_version": str(event.get("backend_version", "")),
        "outcome": str(event.get("outcome", "unknown")),
        "outcome_unknown": bool(event.get("outcome_unknown", False)),
        "args_hash": _sha(event.get("args", {})),
        "latency_ms": event.get("latency_ms"), "ram_mb": event.get("ram_mb"),
    }
    if audit_path:
        path = Path(audit_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(path.parent, 0o700)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        os.chmod(path, 0o600)
    return {"ok": True, "record": record, "payload_persisted": False}


def isolation_plan(*, ram_mb: int = 250, network: str = "off",
                   writable: bool = False) -> dict[str, Any]:
    ram_mb = max(32, min(int(ram_mb), 1400))
    return {"ok": True, "executed": False, "mechanism": "systemd_user_scope",
            "systemd_run_available": bool(shutil.which("systemd-run")),
            "bwrap_available": bool(shutil.which("bwrap")),
            "properties": {"MemoryHigh": f"{int(ram_mb * 1.15)}M",
                           "MemoryMax": f"{int(ram_mb * 1.5)}M",
                           "MemorySwapMax": "64M", "TasksMax": 64,
                           "CPUQuota": "150%", "RuntimeMaxSec": 180},
            "network": network if network in ("off", "egress_allowlist") else "off",
            "mounts": "workspace_rw" if writable else "repo_read_only",
            "env": "allowlist_names_only_no_secret_values",
            "timeout_outcome": "outcome_unknown_no_blind_retry",
            "rollback": "stop scope; core-lite invariato"}
