"""vNext R4 memory/storage ownership, audit and safe migration.

Canonical owners are deliberately separated by domain.  This module never
merges personal stores automatically and audit output contains metadata,
counts and hashes only -- never memory content.
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
import stat
import time
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = 1
MEMORY_COLUMNS = {
    "content_hash": "TEXT",
    "topic_key": "TEXT",
    "deleted_reason": "TEXT",
    "deleted_at": "REAL",
    "archived_at": "REAL",
}

OWNER_LAYERS: tuple[dict[str, Any], ...] = (
    {
        "id": "engram-decisions",
        "owner": "Engram external binary/service",
        "path": "~/.engram/engram.db",
        "state": "live",
        "role": "canonical cross-session decisions/observations; topic_key, revision, review/expiry",
        "write": "engram_save only; legacy sync opt-in",
    },
    {
        "id": "legacy-episodic-memory",
        "owner": "fangbridge.core.memory.MemoryStore + legacy MCP adapter",
        "path": "~/.deepseek/data/memory.db",
        "state": "opt_in",
        "role": "legacy episodic FTS5/semantic store; not canonical decisions",
        "write": "explicit MemoryStore/MCP calls; retention dry-run by default",
    },
    {
        "id": "legacy-fangbridge-db",
        "owner": "fangbridge.core.db legacy pool",
        "path": "~/.deepseek/data/fangbridge.db",
        "state": "excluded",
        "role": "legacy duplicate memories plus registry/work tables; read/audit only until operator gate",
        "write": "no new memory writes; no automatic merge",
    },
    {
        "id": "transcript-recall",
        "owner": "fangbridge.transcript_recall",
        "path": ":memory:",
        "state": "shadow",
        "role": "redacted transcript FTS5, synthetic/eval only; no real ingestion",
        "write": "caller-provided redacted docs only",
    },
    {
        "id": "docs-state",
        "owner": "config/component-state.json + docs/",
        "path": "config/component-state.json",
        "state": "live",
        "role": "component state and documentation source of truth",
        "write": "repository commits",
    },
    {
        "id": "failure-outcome",
        "owner": "observability/free-pool/budget ledgers",
        "path": "~/.local/state/fangbridge/*.sqlite3",
        "state": "live",
        "role": "failure/outcome/quota metadata, no prompts or secrets",
        "write": "append-only ledger writers, mode 600",
    },
)


def content_hash(content: str) -> str:
    return hashlib.sha256((content or "").encode("utf-8")).hexdigest()


def _connect_ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)


def _db_audit(path: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "path": str(path),
        "exists": path.is_file(),
    }
    if not path.is_file():
        return out
    st = path.stat()
    out.update({
        "bytes": st.st_size,
        "mode": oct(stat.S_IMODE(st.st_mode)),
        "private_mode_ok": stat.S_IMODE(st.st_mode) & 0o077 == 0,
    })
    try:
        conn = _connect_ro(path)
        try:
            out["user_version"] = conn.execute("PRAGMA user_version").fetchone()[0]
            out["integrity"] = conn.execute("PRAGMA quick_check").fetchone()[0]
            tables = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
            counts: dict[str, Any] = {}
            for table in tables:
                try:
                    counts[table] = conn.execute(
                        'SELECT COUNT(*) FROM "' + table.replace('"', '""') + '"'
                    ).fetchone()[0]
                except sqlite3.Error as exc:
                    counts[table] = type(exc).__name__
            out["tables"] = counts
            if "memories" in tables:
                cols = {r[1] for r in conn.execute("PRAGMA table_info(memories)")}
                out["memory_columns"] = sorted(cols)
                out["deleted"] = conn.execute(
                    "SELECT COUNT(*) FROM memories WHERE deleted != 0").fetchone()[0] \
                    if "deleted" in cols else None
        finally:
            conn.close()
    except sqlite3.Error as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def _memory_sets(path: Path) -> tuple[set[str], set[str]]:
    if not path.is_file():
        return set(), set()
    conn = _connect_ro(path)
    try:
        rows = conn.execute("SELECT id, content FROM memories").fetchall()
    finally:
        conn.close()
    return ({str(r[0]) for r in rows},
            {content_hash(str(r[1] or "")) for r in rows})


def audit_storage(home: Path | None = None) -> dict[str, Any]:
    """Read-only metadata audit; no content is returned."""
    home = home or Path.home()
    paths = {
        "engram": home / ".engram/engram.db",
        "memory": home / ".deepseek/data/memory.db",
        "fangbridge": home / ".deepseek/data/fangbridge.db",
        "tiered_memory": home / ".deepseek/data/tiered_memory.db",
    }
    result: dict[str, Any] = {
        "schema": "fangbridge.memory-storage-audit/1",
        "owners": list(OWNER_LAYERS),
        "databases": {name: _db_audit(path) for name, path in paths.items()},
        "migration": {
            "target_user_version": SCHEMA_VERSION,
            "automatic_merge": False,
            "real_data_migrated": False,
        },
    }
    mem_ids, mem_hashes = _memory_sets(paths["memory"])
    fb_ids, fb_hashes = _memory_sets(paths["fangbridge"])
    result["overlap_memory_fangbridge"] = {
        "id_overlap": len(mem_ids & fb_ids),
        "content_hash_overlap": len(mem_hashes & fb_hashes),
        "memory_unique_content_hashes": len(mem_hashes),
        "fangbridge_unique_content_hashes": len(fb_hashes),
    }
    result["findings"] = [
        f"{name}: mode {db.get('mode')} is not private (600 recommended)"
        for name, db in result["databases"].items()
        if db.get("exists") and not db.get("private_mode_ok")
    ]
    return result


def _backup_sqlite(path: Path, backup_dir: Path | None = None) -> Path:
    backup_dir = backup_dir or path.parent / "backups-r4"
    backup_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(backup_dir, 0o700)
    except OSError:
        pass
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = backup_dir / f"{path.stem}-pre-r4-{stamp}.db"
    src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
        dst.execute("PRAGMA integrity_check").fetchone()
    finally:
        dst.close()
        src.close()
    os.chmod(dest, 0o600)
    return dest


def migrate_memory_db(
    path: str | Path,
    *,
    dry_run: bool = True,
    backup_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Additive v1 migration.  Existing DBs are backed up before apply."""
    db_path = Path(path).expanduser()
    if str(db_path) == ":memory:":
        return {"path": ":memory:", "dry_run": dry_run, "applied": False,
                "from_version": 0, "to_version": SCHEMA_VERSION}
    existed = db_path.is_file() and db_path.stat().st_size > 0
    current = 0
    columns: set[str] = set()
    if existed:
        conn = _connect_ro(db_path)
        try:
            current = int(conn.execute("PRAGMA user_version").fetchone()[0])
            columns = {r[1] for r in conn.execute("PRAGMA table_info(memories)")}
        finally:
            conn.close()
    if current > SCHEMA_VERSION:
        raise ValueError(
            f"memory DB schema version {current} is newer than supported {SCHEMA_VERSION}")
    missing = sorted(set(MEMORY_COLUMNS) - columns)
    plan = {
        "path": str(db_path),
        "dry_run": dry_run,
        "applied": False,
        "existed": existed,
        "from_version": current,
        "to_version": SCHEMA_VERSION,
        "missing_columns": missing,
        "backup": None,
    }
    if dry_run or (current == SCHEMA_VERSION and not missing):
        return plan
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if existed:
        plan["backup"] = str(_backup_sqlite(
            db_path, Path(backup_dir).expanduser() if backup_dir else None))
    conn = sqlite3.connect(db_path, timeout=5)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS memories("
            "id TEXT PRIMARY KEY, content TEXT, embedding TEXT, "
            "confidence REAL DEFAULT 1.0, collection TEXT DEFAULT 'observation', "
            "created_at REAL, updated_at REAL, access_count INTEGER DEFAULT 0, "
            "last_access REAL, deleted INTEGER DEFAULT 0, tags TEXT, "
            "linked_ids TEXT DEFAULT '[]', trace TEXT DEFAULT 'hippocampal', "
            "consolidation_count INTEGER DEFAULT 0)")
        cols = {r[1] for r in conn.execute("PRAGMA table_info(memories)")}
        for name, ddl in MEMORY_COLUMNS.items():
            if name not in cols:
                conn.execute(f"ALTER TABLE memories ADD COLUMN {name} {ddl}")
        for mid, content in conn.execute(
                "SELECT id, content FROM memories "
                "WHERE content_hash IS NULL OR content_hash=''").fetchall():
            conn.execute(
                "UPDATE memories SET content_hash=? WHERE id=?",
                (content_hash(str(content or "")), mid))
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_memories_content_hash "
            "ON memories(content_hash, collection, deleted)")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_memories_topic "
            "ON memories(topic_key, deleted)")
        conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        conn.commit()
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"memory DB integrity_check failed: {integrity}")
    finally:
        conn.close()
    try:
        os.chmod(db_path, 0o600)
    except OSError:
        pass
    plan["applied"] = True
    return plan


def apply_recall_budget(
    items: Iterable[dict[str, Any]],
    *,
    budget_tokens: int = 800,
    top_k: int = 10,
) -> list[dict[str, Any]]:
    """Dedup exact content, flag topic conflicts and cap estimated tokens."""
    budget_chars = max(0, int(budget_tokens)) * 4
    seen_hashes: set[str] = set()
    topic_hashes: dict[str, set[str]] = {}
    prepared: list[dict[str, Any]] = []
    for raw in items:
        item = dict(raw)
        content = str(item.get("content") or item.get("snippet") or "")
        digest = str(item.get("content_hash") or content_hash(content))
        if digest in seen_hashes:
            continue
        seen_hashes.add(digest)
        item["content_hash"] = digest
        topic = str(item.get("topic_key") or item.get("topic") or item.get("title") or "")
        if topic:
            topic_hashes.setdefault(topic, set()).add(digest)
            item["topic_key"] = topic
        prepared.append(item)
    out: list[dict[str, Any]] = []
    used = 0
    for item in prepared[:max(0, int(top_k))]:
        content = str(item.get("content") or item.get("snippet") or "")
        remaining = budget_chars - used
        if remaining <= 0:
            break
        if len(content) > remaining:
            content = content[:remaining]
            item["truncated"] = True
        if "content" in item or content:
            item["content"] = content
        topic = str(item.get("topic_key") or "")
        item["conflict"] = bool(topic and len(topic_hashes.get(topic, set())) > 1)
        item["estimated_tokens"] = (len(content) + 3) // 4
        used += len(content)
        out.append(item)
    return out


PERSONAL_DB_PATHS = (
    ".engram/engram.db",
    ".deepseek/data/memory.db",
    ".deepseek/data/fangbridge.db",
    ".deepseek/data/tiered_memory.db",
)


def secure_db_permissions(
    home: Path | None = None, *, dry_run: bool = True,
    expected_uid: int | None = None,
) -> dict[str, Any]:
    """Chmod personal DBs (+wal/shm) to 600, dry-run by default.

    Safe/reversible only: refuses symlinks and files not owned by the
    expected uid (default: current user), records previous modes as the
    rollback, reads no content.  WAL/SHM may be recreated by a running
    service with its umask; the main DB mode persists.
    """
    home = home or Path.home()
    uid = os.getuid() if expected_uid is None else int(expected_uid)
    entries: list[dict[str, Any]] = []
    for rel in PERSONAL_DB_PATHS:
        for suffix in ("", "-wal", "-shm"):
            path = home / (rel + suffix)
            entry: dict[str, Any] = {"path": str(path), "exists": path.exists(),
                                     "applied": False}
            if path.is_symlink():
                entry["error"] = "symlink_refused"
                entries.append(entry)
                continue
            if not path.is_file():
                entries.append(entry)
                continue
            st = path.stat()
            entry.update({"owner_uid": st.st_uid,
                          "mode_before": oct(stat.S_IMODE(st.st_mode)),
                          "mode_after": oct(stat.S_IMODE(st.st_mode))})
            if st.st_uid != uid:
                entry["error"] = "owner_mismatch_refused"
            elif not dry_run and stat.S_IMODE(st.st_mode) != 0o600:
                os.chmod(path, 0o600)
                entry["applied"] = True
                entry["mode_after"] = oct(stat.S_IMODE(path.stat().st_mode))
            entries.append(entry)
    return {"schema": "fangbridge.secure-db-permissions/1",
            "dry_run": dry_run, "target_mode": "0o600",
            "rollback": "chmod previous mode_before per entry",
            "entries": entries,
            "errors": [e for e in entries if "error" in e]}


def data_lifecycle_gate(
    action: str, *, explicit_gate: bool = False,
    backup_verified: bool = False, rollback_plan: str = "",
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evidence gate for irreversible personal-data actions.

    Merge/purge/real-transcript ingestion/vector-resident are never
    authorised by code alone: operator's explicit gate, a verified backup,
    a rollback plan and counts/hash evidence are all required.  This
    function only evaluates; it performs no data action.
    """
    allowed_actions = {"merge", "purge", "ingest_real_transcripts",
                       "vector_resident", "chmod_personal_db"}
    evidence = evidence or {}
    missing: list[str] = []
    if action not in allowed_actions:
        missing.append("unknown_action")
    if action == "chmod_personal_db":
        # Reversible and owner-checked: explicit apply is enough.
        if not explicit_gate:
            missing.append("explicit_gate")
    else:
        if not explicit_gate:
            missing.append("explicit_gate_operator")
        if not backup_verified:
            missing.append("backup_verified_hash")
        if not rollback_plan.strip():
            missing.append("rollback_plan")
        if not evidence.get("counts") and not evidence.get("hashes"):
            missing.append("evidence_counts_or_hashes")
    return {"action": action, "allowed": not missing, "missing": missing,
            "performed": False,
            "note": "gate evaluation only; no merge/purge/ingestion performed"}
