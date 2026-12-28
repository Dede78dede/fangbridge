"""Fase214 ledger unico append-only + dashboard celle/passport (shadow).

Piano212 Fase3: una vista sola outcome/provider/executor/budget/lane/
passport. Migrazione additiva: i ledger sorgente restano read-only,
l'import e idempotente (dedup source+kind+source_id) e puo fare backup
600 delle sorgenti prima di leggere. Solo metadati/hash: mai prompt,
risposte, output tool o valori segreti; meta filtrata da allowlist.
Il gate promozione resta quello operator: beneficio mediano >=10%,
qualita/latenza/turni senza regressione, zero critici, eligible non
promuove mai da solo.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
STATE = Path.home() / ".local/state/fangbridge"
DEFAULT = STATE / "unified-ledger.sqlite3"
KINDS = {"outcome", "provider", "executor", "budget", "lane",
         "passport_probe", "embed"}
META_ALLOW = {
    "verifier", "source", "phase", "session_hash", "alias", "status",
    "neurons", "error_kind", "input_type", "texts", "cache_hits",
    "exit_code", "ram_peak_mb", "pss_peak_mb", "rss_peak_mb", "scope",
    "proposer", "decision", "credit_cap", "credit_usage", "prompt_chars",
    "complexity", "capability", "promotion_cell", "promoted", "execution",
    "context_budget_tokens", "meta_router", "turns", "pair_id",
    "fresh_complete", "passports", "stale", "network_calls",
    "provider_calls", "idempotency_hash", "reasoning_tokens",
    "cache_hit", "input_tokens", "task_class",
}
# Note free-pool strutturate da doc186/189 e config/free-pool.toml:
# valori UNKNOWN dichiarati, nessun numero inventato.
FREE_NOTES = [
    {"provider": "inferway-free", "role": "esplorazione voluminosa PUBLIC",
     "quota": "1.5M token-eq/giorno + pack 20M scade 2027-01-25",
     "source": "doc186; config/free-pool.toml"},
    {"provider": "baseten-credits", "role": "trial mirato Model APIs PUBLIC",
     "quota": "UNKNOWN: saldo/budget Enforce da console operator",
     "source": "doc189; mai dedicated/training"},
    {"provider": "malibu-free", "role": "fallback batch PUBLIC, breaker 429",
     "quota": "1M/giorno dichiarato; community non-TEE",
     "source": "doc187; mai INTERNAL/SECRET/PII"},
    {"provider": "manus-task-shadow", "role": "task asincroni PUBLIC",
     "quota": "cap locale 100/task 300/giorno 1500/mese; credit_usage null",
     "source": "doc185"},
]


def _chmod600(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _clean_meta(meta: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in (meta or {}).items():
        if key not in META_ALLOW:
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            out[key] = value[:200] if isinstance(value, str) else value
        elif isinstance(value, list):
            out[key] = [str(v)[:80] for v in value[:20]]
    return out


class UnifiedLedger:
    """Ledger unico append-only; vecchi ledger restano sorgenti read-only."""

    def __init__(self, path: Path | str = DEFAULT) -> None:
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS events(
              id INTEGER PRIMARY KEY, ts REAL, kind TEXT, source TEXT,
              source_id TEXT, experiment TEXT, variant TEXT, route TEXT,
              provider TEXT, model TEXT, data_class TEXT,
              input_tokens INTEGER, cache_miss INTEGER,
              output_tokens INTEGER, total_tokens INTEGER,
              latency_ms REAL, quality REAL, critical INTEGER,
              outcome TEXT, task_hash TEXT, meta_json TEXT,
              UNIQUE(source, kind, source_id))""")
        self.db.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_exp "
            "ON events(experiment, variant)")
        self.db.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind, ts)")
        self.db.commit()
        _chmod600(self.path)

    def close(self) -> None:
        self.db.close()

    def record(self, *, kind: str, source: str, source_id: str,
               ts: float | None = None, experiment: str = "",
               variant: str = "", route: str = "", provider: str = "",
               model: str = "", data_class: str = "internal",
               input_tokens: int = 0, cache_miss: int = 0,
               output_tokens: int = 0, total_tokens: int | None = None,
               latency_ms: float = 0, quality: float | None = None,
               critical: bool = False, outcome: str = "",
               task_hash: str = "",
               meta: dict[str, Any] | None = None) -> bool:
        """True se inserito, False se duplicato (idempotente)."""
        if kind not in KINDS:
            raise ValueError(f"kind sconosciuto: {kind}")
        dc = str(data_class or "internal").lower()
        if dc == "secret" and kind in ("provider", "embed"):
            raise ValueError("SECRET mai provider/embed/web/free")
        if dc != "public" and route in ("free_public", "dsh_shadow"):
            raise ValueError("free/dsh_shadow solo public")
        if isinstance(ts, str):
            try:
                ts = datetime.fromisoformat(
                    ts.replace("Z", "+00:00")).timestamp()
            except ValueError:
                ts = None
        total = (int(total_tokens) if total_tokens is not None
                 else int(cache_miss or input_tokens or 0)
                 + int(output_tokens or 0))
        cur = self.db.execute(
            """INSERT OR IGNORE INTO events(ts,kind,source,source_id,
              experiment,variant,route,provider,model,data_class,
              input_tokens,cache_miss,output_tokens,total_tokens,
              latency_ms,quality,critical,outcome,task_hash,meta_json)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (float(ts if ts is not None else time.time()), kind, source,
             str(source_id), experiment, variant, route, provider, model,
             dc, int(input_tokens or 0), int(cache_miss or 0),
             int(output_tokens or 0), total, float(latency_ms or 0),
             quality, int(bool(critical)), outcome, task_hash,
             json.dumps(_clean_meta(meta), sort_keys=True)))
        self.db.commit()
        return cur.rowcount > 0

    # -- import sorgenti read-only -------------------------------------
    def _rows(self, path: Path, table: str) -> list[dict[str, Any]]:
        if not path.is_file():
            return []
        db = sqlite3.connect(f"file:{quote(str(path))}?mode=ro",
                             uri=True, timeout=2)
        db.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in db.execute(
                f"SELECT * FROM {table} LIMIT 50000")]
        except sqlite3.Error:
            return []
        finally:
            db.close()

    def import_sources(self, state: Path | str = STATE,
                       backup_dir: Path | str | None = None
                       ) -> dict[str, Any]:
        state = Path(state).expanduser()
        sources = {
            "outcome-ab": state / "outcome-ab.sqlite3",
            "budget": state / "codewhale-budget-ledger.sqlite3",
            "free-pool": state / "free-pool-ledger.sqlite3",
            "proxy-shadow": state / "proxy-shadow-ledger.sqlite3",
            "embed-shadow": state / "embed-shadow.sqlite3",
            "lazy-executor": state / "lazy-executor/lazy-executor.sqlite3",
            "manus": state / "manus-shadow/ledger.jsonl",
            "lane": state / "lane-allocator.jsonl",
        }
        backup: dict[str, Any] | None = None
        if backup_dir:
            backup = self._backup(sources, Path(backup_dir).expanduser())
        counts: dict[str, dict[str, int]] = {}

        def add(name: str, inserted: bool) -> None:
            slot = counts.setdefault(name, {"imported": 0, "skipped": 0})
            slot["imported" if inserted else "skipped"] += 1

        for r in self._rows(sources["outcome-ab"], "outcomes"):
            add("outcome-ab", self.record(
                kind="outcome", source="outcome-ab", source_id=str(r["id"]),
                ts=r.get("ts"), experiment=r.get("experiment") or "",
                variant=r.get("variant") or "", route=r.get("route") or "",
                provider=r.get("provider") or "", model=r.get("model") or "",
                data_class=r.get("data_class") or "internal",
                cache_miss=int(r.get("cache_miss") or 0),
                output_tokens=int(r.get("output_tokens") or 0),
                latency_ms=float(r.get("latency_ms") or 0),
                quality=r.get("quality"),
                critical=bool(r.get("critical")),
                outcome=r.get("outcome") or "",
                task_hash=r.get("task_hash") or "",
                meta={"verifier": r.get("verifier"),
                      "source": r.get("source")}))
        for r in self._rows(sources["budget"], "budget_usage"):
            session = str(r.get("session") or "")
            add("budget", self.record(
                kind="budget", source="budget", source_id=str(r["id"]),
                ts=r.get("ts"), route=r.get("task_class") or "",
                provider=r.get("provider") or "", model=r.get("model") or "",
                data_class=r.get("data_class") or "internal",
                input_tokens=int(r.get("input_tokens") or 0),
                cache_miss=int(r.get("cache_miss") or 0),
                output_tokens=int(r.get("output_tokens") or 0),
                outcome=r.get("outcome") or "",
                meta={"phase": r.get("phase"),
                      "session_hash": hashlib.sha256(
                          session.encode()).hexdigest()[:16],
                      "cache_hit": r.get("cache_hit"),
                      "reasoning_tokens": r.get("reasoning_tokens"),
                      "task_class": r.get("task_class")}))
        for name, kind in (("free-pool", "provider"),
                           ("proxy-shadow", "provider")):
            for r in self._rows(sources[name], "calls"):
                add(name, self.record(
                    kind=kind, source=name, source_id=str(r["id"]),
                    ts=r.get("ts"), provider=r.get("provider") or "",
                    model=r.get("model") or "",
                    data_class=r.get("data_class") or "public",
                    input_tokens=int(r.get("tokens_in") or 0),
                    cache_miss=int(r.get("tokens_in") or 0),
                    output_tokens=int(r.get("tokens_out") or 0),
                    latency_ms=float(r.get("latency_ms") or 0),
                    outcome=str(r.get("outcome") or r.get("status") or ""),
                    meta={"alias": r.get("alias"), "status": r.get("status"),
                          "neurons": r.get("neurons"),
                          "error_kind": r.get("error_kind"),
                          "idempotency_hash": r.get("idempotency_hash")}))
        for i, r in enumerate(self._rows(sources["embed-shadow"],
                                         "embed_ledger")):
            add("embed-shadow", self.record(
                kind="embed", source="embed-shadow",
                source_id=f"{r.get('ts')}:{i}", ts=r.get("ts"),
                provider=r.get("provider") or "", model=r.get("model") or "",
                data_class=r.get("data_class") or "public",
                latency_ms=float(r.get("latency_ms") or 0),
                outcome=str(r.get("status") or ""),
                meta={"input_type": r.get("input_type"),
                      "texts": r.get("texts"),
                      "cache_hits": r.get("cache_hits"),
                      "error_kind": r.get("error_kind")}))
        for r in self._rows(sources["lazy-executor"], "outcomes"):
            add("lazy-executor", self.record(
                kind="executor", source="lazy-executor",
                source_id=str(r["id"]), ts=r.get("ts"),
                route=r.get("component") or "",
                data_class=r.get("data_class") or "internal",
                latency_ms=float(r.get("latency_ms") or 0),
                critical=bool(r.get("critical")),
                outcome=r.get("outcome") or "",
                task_hash=r.get("task_hash") or "",
                meta={"exit_code": r.get("exit_code"),
                      "ram_peak_mb": r.get("ram_peak_mb"),
                      "pss_peak_mb": r.get("pss_peak_mb"),
                      "rss_peak_mb": r.get("rss_peak_mb"),
                      "scope": r.get("scope"),
                      "proposer": r.get("proposer"),
                      "decision": r.get("decision")}))
        manus = sources["manus"]
        if manus.is_file():
            for i, line in enumerate(manus.read_text(
                    encoding="utf-8", errors="ignore").splitlines()):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                add("manus", self.record(
                    kind="provider", source="manus",
                    source_id=str(r.get("id") or i),
                    provider="manus", model="lite",
                    data_class=r.get("data_class") or "public",
                    outcome=str(r.get("status") or ""),
                    task_hash=str(r.get("prompt_sha256") or ""),
                    meta={"credit_cap": r.get("credit_cap"),
                          "credit_usage": r.get("credit_usage"),
                          "prompt_chars": r.get("prompt_chars")}))
        lane = sources["lane"]
        if lane.is_file():
            for i, line in enumerate(lane.read_text(
                    encoding="utf-8", errors="ignore").splitlines()):
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                add("lane", self.record(
                    kind="lane", source="lane",
                    source_id=f"{r.get('ts')}:{i}", ts=r.get("ts"),
                    route=r.get("lane") or "",
                    provider=r.get("provider") or "",
                    data_class=r.get("data_class") or "internal",
                    outcome=str(r.get("execution") or ""),
                    task_hash=str(r.get("prompt_hash") or ""),
                    meta={"complexity": r.get("complexity"),
                          "capability": r.get("capability"),
                          "promotion_cell": r.get("promotion_cell"),
                          "promoted": r.get("promoted"),
                          "execution": r.get("execution"),
                          "context_budget_tokens":
                              r.get("context_budget_tokens"),
                          "meta_router": r.get("meta_router")}))
        return {"schema": "fangbridge.unified-ledger-import/1",
                "sources": counts, "backup": backup,
                "total_events": self.count(),
                "note": "sorgenti read-only; import idempotente dedup"}

    def _backup(self, sources: dict[str, Path],
                backup_dir: Path) -> dict[str, Any]:
        backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            os.chmod(backup_dir, 0o700)
        except OSError:
            pass
        manifest: dict[str, str] = {}
        for name, path in sources.items():
            if not path.is_file():
                continue
            dest = backup_dir / f"{name}-{path.name}"
            shutil.copyfile(path, dest)
            _chmod600(dest)
            manifest[dest.name] = hashlib.sha256(
                dest.read_bytes()).hexdigest()
        manifest_path = backup_dir / "MANIFEST.sha256.json"
        manifest_path.write_text(json.dumps(manifest, indent=2,
                                            sort_keys=True),
                                 encoding="utf-8")
        _chmod600(manifest_path)
        return {"dir": str(backup_dir), "files": len(manifest),
                "mode": "700/600"}

    # -- query / gate / dashboard --------------------------------------
    def count(self) -> int:
        return int(self.db.execute(
            "SELECT count(*) FROM events").fetchone()[0])

    def summary(self) -> dict[str, Any]:
        by_kind = {r[0]: r[1] for r in self.db.execute(
            "SELECT kind,count(*) FROM events GROUP BY kind")}
        by_source = {r[0]: r[1] for r in self.db.execute(
            "SELECT source,count(*) FROM events GROUP BY source")}
        experiments = [dict(r) for r in self.db.execute(
            """SELECT experiment,variant,data_class,count(*) n,
              round(avg(quality),3) quality_mean,sum(critical) critical
              FROM events WHERE kind='outcome' AND experiment<>''
              GROUP BY experiment,variant,data_class
              ORDER BY experiment,variant""")]
        return {"schema": "fangbridge.unified-ledger/1",
                "path": str(self.path),
                "mode": oct(self.path.stat().st_mode & 0o777)
                if self.path.exists() else None,
                "total_events": self.count(), "by_kind": by_kind,
                "by_source": by_source, "experiments": experiments,
                "privacy": "solo metadati/hash; mai prompt/risposte/segreti"}

    def pairs(self, experiment: str) -> list[dict[str, Any]]:
        """Coppie control/treatment: task_hash uguale, poi sequenziali.

        Fase209 usa stesso task_hash per braccio; Fase207 hash diversi:
        fallback dichiarato = accoppiamento sequenziale per data_class
        in ordine di registrazione (control poi treatment).
        """
        rows = [dict(r) for r in self.db.execute(
            """SELECT * FROM events WHERE kind='outcome'
               AND experiment=? ORDER BY id""", (experiment,))]
        for r in rows:
            r["meta"] = json.loads(r.pop("meta_json") or "{}")

        def arm(r: dict[str, Any]) -> dict[str, Any]:
            return {"total_tokens": r["total_tokens"],
                    "cache_miss": r["cache_miss"],
                    "output_tokens": r["output_tokens"],
                    "quality": r["quality"], "latency_ms": r["latency_ms"],
                    "turns": r["meta"].get("turns", 1),
                    "critical": bool(r["critical"]),
                    "data_class": r["data_class"], "route": r["route"]}

        pairs: list[dict[str, Any]] = []
        used: set[int] = set()
        by_hash: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            if r["task_hash"]:
                by_hash.setdefault(r["task_hash"], []).append(r)
        for task_hash, group in by_hash.items():
            controls = [r for r in group if r["variant"] == "control"]
            treatments = [r for r in group if r["variant"] == "treatment"]
            for c, t in zip(controls, treatments):
                pairs.append({"pair_id": task_hash[:12],
                              "data_class": c["data_class"],
                              "pairing": "task_hash",
                              "control": arm(c), "treatment": arm(t)})
                used.add(c["id"]); used.add(t["id"])
        rest = [r for r in rows if r["id"] not in used]
        pending: dict[str, dict[str, Any]] = {}
        for r in rest:
            dc = r["data_class"]
            if r["variant"] == "control":
                pending[dc] = r
            elif r["variant"] == "treatment" and dc in pending:
                c = pending.pop(dc)
                pairs.append({"pair_id": f"seq-{c['id']}-{r['id']}",
                              "data_class": dc, "pairing": "sequential",
                              "control": arm(c), "treatment": arm(r)})
        pairs.sort(key=lambda p: p["pair_id"])
        return pairs

    def gate(self, experiment: str, cell: str | None = None,
             root: Path | str = ROOT) -> dict[str, Any]:
        from fangbridge.lane_allocator import load_config, promotion_gate
        pairs = self.pairs(experiment)
        result = promotion_gate(pairs, load_config(root), cell=cell)
        result["experiment"] = experiment
        result["pairing"] = sorted({p["pairing"] for p in pairs})
        result["source"] = "unified-ledger"
        return result


def dashboard(root: Path | str = ROOT,
              ledger_path: Path | str = DEFAULT) -> dict[str, Any]:
    """Vista read-only: ledger, celle, passport TTL, note free-pool."""
    from fangbridge.capability_passport import passport_status, load_registry
    from fangbridge.lane_allocator import load_config
    root = Path(root)
    cfg = load_config(root)
    cells = {}
    for name, cell in (cfg.get("promotion_cells") or {}).items():
        cells[name] = {k: cell.get(k) for k in (
            "enabled", "data_class", "metric", "benefit_ratio",
            "min_pairs", "eligible", "promoted", "evidence_pairs",
            "evidence_benefit_median")}
    passports = []
    for p in load_registry(root).get("passports", []):
        st = passport_status(p)
        passports.append({"id": p["id"], "fresh": st["fresh"],
                          "complete": st["complete"],
                          "age_days": st["age_days"],
                          "ttl_days": st["ttl_days"],
                          "expires_in_days": (st["ttl_days"] - st["age_days"]
                                              if st["age_days"] is not None
                                              else None),
                          "epistemic_status": st["epistemic_status"]})
    ledger = UnifiedLedger(ledger_path)
    try:
        summary = ledger.summary()
    finally:
        ledger.close()
    return {"schema": "fangbridge.ledger-dashboard/1", "mode": "shadow",
            "zero_pay": bool(cfg.get("zero_pay", True)),
            "ledger": summary, "cells": cells,
            "passports": {"total": len(passports),
                          "fresh_complete": sum(
                              1 for p in passports
                              if p["fresh"] and p["complete"]),
                          "stale_or_incomplete": [
                              p["id"] for p in passports
                              if not (p["fresh"] and p["complete"])],
                          "items": passports},
            "free_pool_notes": FREE_NOTES,
            "gate": "beneficio>=10% nessuna regressione critici0 operator",
            "rollback": "core-lite + CLI broker; ledger unico rimovibile, "
                        "sorgenti read-only intatte"}
