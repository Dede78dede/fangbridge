"""Fase208 Capability Passport misurato (shadow, zero-pay).

Traduce la metanalisi Qwen in metodo FangBridge/DeepSeek/CodeWhale:
una capacita' e' fidata solo con probe datato, ambiente/limiti noti,
egress per classe dati, assenze esplicite, TTL e fallback. Il passport
non promuove nulla: promozione per cella richiede outcome appaiati con
beneficio mediano >=10%, nessuna regressione e gate operator.

Probe locali: argv fissi, niente shell, niente rete/provider, niente
segreti. Provider free/pay usano evidenza eval gia' registrata finche'
un nuovo probe PUBLIC economico non viene approvato/eseguito.
"""
from __future__ import annotations

import json
import resource
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "config/capability-passports.json"
DATA_CLASSES = {"public", "internal", "secret"}
EPISTEMIC = {"measured", "measured_prior", "declared", "inferred", "unknown"}
ALIASES = {
    "inferway-free": "inferway-provider",
    "baseten-credits": "baseten-provider",
    "malibu-free": "malibu-provider",
    "munito-free": "munito-provider",
    "regolo-trial": "regolo-provider",
    "kilo-free-anon": "kilo-provider",
    "pollinations-night": "pollinations-night",
    "atlas-max3": "capability-atlas",
    "engram-ft5-atlas-max3": "engram-core",
    "math-evidence": "sympy-local",
    "git-status": "git-local",
    "free-pool": "inferway-provider",
}
_cache: tuple[float, dict[str, Any]] | None = None


def load_registry(root: Path | str = ROOT) -> dict[str, Any]:
    global _cache
    path = Path(root) / "config/capability-passports.json"
    if not path.is_file():
        return {"schema": "fangbridge.capability-passports/1", "passports": []}
    mtime = path.stat().st_mtime
    if _cache and _cache[0] == mtime and Path(root) == ROOT:
        return _cache[1]
    data = json.loads(path.read_text(encoding="utf-8"))
    if Path(root) == ROOT:
        _cache = (mtime, data)
    return data


def _parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def passport_status(p: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    epi = p.get("epistemic") or {}
    probed = _parse_date(epi.get("probe_date"))
    ttl = int(epi.get("ttl_days") or 0)
    age = (today - probed).days if probed else None
    fresh = bool(probed and ttl > 0 and age is not None and 0 <= age <= ttl)
    required = ("id", "kind", "state", "data_classes", "cost", "epistemic",
                "envelope", "egress", "negative", "fallback", "rollback")
    missing = [k for k in required if not p.get(k)]
    env = p.get("envelope") or {}
    for key in ("max_tokens", "timeout_s", "ram_mb", "max_tool_calls",
                "max_retries", "max_output_tokens"):
        if not isinstance(env.get(key), (int, float)) or env[key] < 0:
            missing.append(f"envelope.{key}")
    if epi.get("status") not in EPISTEMIC:
        missing.append("epistemic.status")
    if not probed or ttl <= 0:
        missing.append("epistemic.probe_date/ttl_days")
    return {"id": p.get("id"), "fresh": fresh, "age_days": age,
            "ttl_days": ttl, "complete": not missing, "missing": missing,
            "epistemic_status": epi.get("status"),
            "trusted_shadow": bool(fresh and not missing),
            "promoted": False}


def validate_registry(data: dict[str, Any] | None = None,
                      root: Path | str = ROOT) -> dict[str, Any]:
    data = data or load_registry(root)
    errors: list[str] = []
    seen: set[str] = set()
    for p in data.get("passports", []):
        pid = str(p.get("id") or "")
        if not pid or pid in seen:
            errors.append(f"duplicate_or_missing_id:{pid}")
        seen.add(pid)
        st = passport_status(p)
        if st["missing"]:
            errors.append(f"{pid}:missing={','.join(st['missing'])}")
        classes = set(p.get("data_classes") or [])
        if not classes or not classes <= DATA_CLASSES:
            errors.append(f"{pid}:bad_data_classes")
        for eg in p.get("egress") or []:
            eg_classes = set(eg.get("data_classes") or [])
            dest = str(eg.get("destination") or "")
            if "secret" in eg_classes and dest not in ("local-process", "none"):
                errors.append(f"{pid}:secret_egress:{dest}")
            if p.get("cost") in ("free", "trial") and "internal" in eg_classes:
                errors.append(f"{pid}:free_internal_egress")
            if "internal" in eg_classes and dest not in ("local", "local-process", "none"):
                # Eccezione dichiarata: provider pay ammesso INTERNAL.
                if p.get("cost") != "pay":
                    errors.append(f"{pid}:internal_remote_egress:{dest}")
    return {"schema": "fangbridge.capability-passport-validation/1",
            "passports": len(seen), "errors": errors, "ok": not errors}


def get_passport(pid: str, root: Path | str = ROOT) -> dict[str, Any] | None:
    pid = ALIASES.get(pid, pid)
    for p in load_registry(root).get("passports", []):
        if p.get("id") == pid:
            return p
    return None


def summary(pid: str | None, root: Path | str = ROOT) -> dict[str, Any] | None:
    if not pid:
        return None
    p = get_passport(pid, root)
    if not p:
        return {"id": ALIASES.get(pid, pid), "known": False,
                "trusted_shadow": False, "negative": ["passport_assente"]}
    st = passport_status(p)
    return {"id": p["id"], "known": True, "state": p.get("state"),
            "cost": p.get("cost"), "fresh": st["fresh"],
            "complete": st["complete"], "trusted_shadow": st["trusted_shadow"],
            "epistemic_status": st["epistemic_status"],
            "negative": list(p.get("negative") or [])[:4],
            "fallback": p.get("fallback")}


def egress_decision(pid: str, data_class: str, destination: str,
                    purpose: str = "") -> dict[str, Any]:
    """Matrice classe dati x destinazione x scopo; default deny."""
    dc = data_class.lower()
    base = {"schema": "fangbridge.egress-decision/1", "passport": pid,
            "data_class": dc, "destination": destination, "purpose": purpose}
    if dc == "secret" and destination not in ("local-process", "none"):
        return {**base, "allowed": False,
                "reason": "SECRET mai web/free/skill/modello; solo processo locale"}
    p = get_passport(pid)
    if not p:
        return {**base, "allowed": False, "reason": "passport assente: deny"}
    if dc not in (p.get("data_classes") or []):
        return {**base, "allowed": False,
                "reason": "classe dati non ammessa dal passport"}
    for eg in p.get("egress") or []:
        if eg.get("destination") == destination and dc in (eg.get("data_classes") or []):
            if purpose and eg.get("purposes") and purpose not in eg["purposes"]:
                continue
            return {**base, "allowed": True, "reason": "allowlist passport",
                    "max_payload_kb": eg.get("max_payload_kb")}
    return {**base, "allowed": False, "reason": "destinazione/scopo non in allowlist"}


def envelope_check(pid: str, *, tokens: int = 0, timeout_s: float = 0,
                   ram_mb: float = 0, tool_calls: int = 0,
                   output_tokens: int = 0) -> dict[str, Any]:
    """Budget envelope token/tempo/RAM/tool/output con frammentazione."""
    p = get_passport(pid)
    if not p:
        return {"schema": "fangbridge.budget-envelope/1", "passport": pid,
                "fits": False, "reason": "passport assente"}
    env = p.get("envelope") or {}
    req = {"max_tokens": tokens, "timeout_s": timeout_s, "ram_mb": ram_mb,
           "max_tool_calls": tool_calls, "max_output_tokens": output_tokens}
    over = {k: {"requested": v, "limit": env.get(k)}
            for k, v in req.items() if v > float(env.get(k) or 0)}
    fragments = 1
    for key in ("max_tokens", "timeout_s", "max_tool_calls", "max_output_tokens"):
        limit = float(env.get(key) or 0)
        if limit > 0 and req[key] > limit:
            fragments = max(fragments, -(-int(req[key]) // int(limit)))
    ram_over = "ram_mb" in over  # RAM non si frammenta: ridurre/serializzare.
    return {"schema": "fangbridge.budget-envelope/1", "passport": p["id"],
            "fits": not over, "over": over, "fragments": fragments,
            "max_retries": env.get("max_retries"),
            "action": ("execute" if not over else
                       "reduce_or_serialize_ram" if ram_over else
                       f"fragment_into_{fragments}_checkpointed_units"),
            "outcome_unknown_retry": "never_blind; checkpoint prima del limite"}


def negative_registry(query: str = "") -> list[dict[str, Any]]:
    q = query.lower()
    out = []
    for p in load_registry().get("passports", []):
        negs = [n for n in p.get("negative") or [] if not q or q in n.lower()
                or q in str(p.get("id", "")).lower()]
        if negs:
            out.append({"id": p["id"], "negative": negs,
                        "fallback": p.get("fallback")})
    return out


def _run_fixed(argv: list[str], timeout: float = 10.0) -> dict[str, Any]:
    t0 = time.monotonic()
    try:
        r = subprocess.run(argv, capture_output=True, text=True,
                           timeout=timeout, check=False)
        return {"ok": r.returncode == 0, "returncode": r.returncode,
                "latency_ms": round((time.monotonic() - t0) * 1000, 1),
                "stdout_chars": len(r.stdout), "stderr_chars": len(r.stderr)}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": type(exc).__name__,
                "latency_ms": round((time.monotonic() - t0) * 1000, 1)}


def probe_zero_pay(root: Path | str = ROOT) -> dict[str, Any]:
    """Probe locali reali zero-pay; provider solo evidenza cached."""
    root = Path(root)
    t0 = time.monotonic()
    probes: dict[str, Any] = {}
    probes["python"] = {**_run_fixed([sys.executable, "--version"]),
                        "version": sys.version.split()[0]}
    probes["git-local"] = _run_fixed(
        ["git", "-C", str(root), "status", "--porcelain"])
    probes["codewhale"] = _run_fixed(["codewhale", "--version"])
    try:
        from fangbridge.lane_allocator import classify
        plan = classify("stato git head dirty repo")
        probes["lane-allocator"] = {"ok": plan["lane"] == "deterministic",
                                    "lane": plan["lane"]}
    except Exception as exc:  # probe onesto, non maschera il guasto
        probes["lane-allocator"] = {"ok": False, "error": type(exc).__name__}
    try:
        import sympy
        probes["sympy-local"] = {"ok": str(sympy.simplify("x+x")) == "2*x",
                                 "version": sympy.__version__}
    except Exception as exc:
        probes["sympy-local"] = {"ok": False, "error": type(exc).__name__}
    reg = load_registry(root)
    statuses = [passport_status(p) for p in reg.get("passports", [])]
    return {
        "schema": "fangbridge.capability-probe/1", "mode": "zero_pay_local",
        "network_calls": 0, "provider_calls": 0, "secret_values_read": 0,
        "probes": probes,
        "passports": len(statuses),
        "fresh_complete": sum(1 for s in statuses if s["trusted_shadow"]),
        "stale_or_incomplete": [s["id"] for s in statuses
                                if not s["trusted_shadow"]],
        "provider_evidence": "cached_eval_only; nuovo probe PUBLIC separato",
        "rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "latency_ms": round((time.monotonic() - t0) * 1000, 1),
        "promoted": False,
    }


def promotion_readiness(pid: str, lane_gate: dict[str, Any]) -> dict[str, Any]:
    """Passport fresco + gate10 outcome; eligible != promosso."""
    p = get_passport(pid)
    st = passport_status(p) if p else {"trusted_shadow": False}
    checks = {"passport_fresh_complete": bool(st.get("trusted_shadow")),
              "lane_gate_eligible": bool(lane_gate.get("eligible")),
              "benefit_ge_10pct": bool((lane_gate.get("checks") or {})
                                       .get("benefit_ge_10pct")),
              "zero_critical": bool((lane_gate.get("checks") or {})
                                    .get("zero_critical"))}
    return {"schema": "fangbridge.passport-promotion-readiness/1",
            "passport": ALIASES.get(pid, pid), "checks": checks,
            "eligible": all(checks.values()), "promoted": False,
            "gate": "operator esplicito sempre richiesto"}



LOCAL_PROBE_IDS = {"git-local": "git-local", "codewhale": "codewhale-0.10.5",
                   "lane-allocator": "lane-allocator",
                   "sympy-local": "sympy-local"}


def refresh_local(root: Path | str = ROOT,
                  probe: dict[str, Any] | None = None,
                  write: bool = False) -> dict[str, Any]:
    """Fase214: rinnova probe_date solo passport locali provati ok.

    Provider free/trial e componenti non provati in locale restano con
    evidenza cached/TTL: stale dichiarato, mai freschezza inventata.
    write=False default (dry-run); scrittura solo esplicita.
    """
    root = Path(root)
    probe = probe or probe_zero_pay(root)
    ok = {pid for key, pid in LOCAL_PROBE_IDS.items()
          if (probe.get("probes") or {}).get(key, {}).get("ok")}
    reg = load_registry(root)
    refreshed, not_refreshed = [], []
    today = date.today().isoformat()
    for rec in reg.get("passports", []):
        if rec.get("id") in ok:
            refreshed.append(rec["id"])
            if write:
                epi = rec.setdefault("epistemic", {})
                epi["probe_date"] = today
                epi["status"] = "measured"
                epi["source"] = f"probe locale zero-pay {today} fase214"
        elif rec.get("id") in set(LOCAL_PROBE_IDS.values()):
            not_refreshed.append(rec["id"])
    if write and refreshed:
        path = root / "config/capability-passports.json"
        path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        global _cache
        _cache = None
    return {"schema": "fangbridge.passport-refresh/1", "write": write,
            "refreshed": sorted(refreshed),
            "not_refreshed": sorted(not_refreshed),
            "provider_evidence": "cached_eval_only; TTL dichiarato",
            "promoted": False}


def status(root: Path | str = ROOT) -> dict[str, Any]:
    reg = load_registry(root)
    items = []
    for p in reg.get("passports", []):
        st = passport_status(p)
        items.append({"id": p["id"], "kind": p.get("kind"),
                      "state": p.get("state"), "cost": p.get("cost"),
                      "fresh": st["fresh"], "complete": st["complete"],
                      "epistemic_status": st["epistemic_status"]})
    return {"schema": "fangbridge.capability-passport-status/1",
            "mode": "shadow", "zero_pay": True, "passports": items,
            "validation": validate_registry(reg, root),
            "rollback": "core-lite + CLI broker; passport shadow rimovibile"}
