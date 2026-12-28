"""Fase243: catalogo public-apis in quarantena offline.

Snapshot pinnato (commit+SHA-256) di public-apis/public-apis (MIT),
sezioni sponsor/MCP escluse a ingestione, indice locale FTS5/BM25.
Nessuna rete a query-time, nessuna chiamata alle API elencate, nessuna
attivazione automatica: usare una voce richiede il gate per-item operator
(docs ufficiali, carta?, eleggibilita EU/IT, rate limit, PUBLIC only,
registrazione operator, caps shadow). Il fetch di un nuovo snapshot e un
passo manuale approvato, mai automatico: questo modulo non fa rete.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
from typing import Any
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fangbridge.paths import fangbridge_root

SCHEMA = "fangbridge.public-apis-manifest/1"
SNAPSHOT_REL = "data/quarantine/public-apis/README.snapshot.md"
LICENSE_REL = "data/quarantine/public-apis/LICENSE.upstream"
MANIFEST_REL = "config/public-apis-manifest.json"
EXCLUDED_SECTIONS = ("APILayer APIs", "MCP Servers")
MARKETPLACE_HOSTS = ("rapidapi.com", "apilayer.com", "postman.com")
TRACKING_PARAMS = {"fpr", "ref", "referral", "affiliate", "source"}
_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
_CATEGORY = re.compile(r"^###\s+(.+?)\s*$")
_TOKEN = re.compile(r"[A-Za-z0-9]+")


@dataclass
class ApiEntry:
    name: str
    url: str
    description: str
    auth: str
    https: str
    cors: str
    categories: list[str] = field(default_factory=list)
    marketplace: bool = False
    occurrences: int = 1


def normalize_url(url: str) -> str:
    """URL canonico: host minuscolo, tracking rimossi, slash finale via."""
    parts = urlsplit(url.strip())
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query)
                       if not k.lower().startswith("utm_")
                       and k.lower() not in TRACKING_PARAMS])
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(),
                       path, query, ""))


def canonical_key(url: str) -> str:
    parts = urlsplit(normalize_url(url))
    return f"{parts.netloc}{parts.path.rstrip('/')}"


def _clean(cell: str) -> str:
    return cell.strip().strip("`").strip()


def parse_readme(text: str) -> tuple[list[ApiEntry], dict[str, int]]:
    """Parse solo categorie dopo '## Index'; sponsor/MCP contate escluse."""
    entries: dict[str, ApiEntry] = {}
    stats = {"rows_total": 0, "rows_excluded_sponsor_mcp": 0,
             "rows_unparsed": 0, "duplicates_merged": 0,
             "conflicts": 0, "categories": 0}
    in_index = False
    category: str | None = None
    excluded = False
    for line in text.splitlines():
        if line.startswith("## Index"):
            in_index, category, excluded = True, None, False
            continue
        if line.startswith("## ") and in_index:
            in_index, category = False, None
            continue
        match = _CATEGORY.match(line)
        if match:
            name = match.group(1)
            if not in_index:
                excluded = name in EXCLUDED_SECTIONS
                category = None
            else:
                category, excluded = name, False
                stats["categories"] += 1
            continue
        if line.startswith("## "):
            excluded = line[3:].strip() in EXCLUDED_SECTIONS
            category = None
            continue
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0] in ("API", "Name") \
                or set(cells[0]) <= set(":- "):
            continue
        link = _LINK.search(cells[0])
        if not link:
            continue
        if excluded or category is None:
            stats["rows_excluded_sponsor_mcp"] += 1
            continue
        if len(cells) < 5:
            stats["rows_unparsed"] += 1
            continue
        stats["rows_total"] += 1
        name, url = link.group(1).strip(), normalize_url(link.group(2))
        description = " | ".join(cells[1:-3]).strip()
        auth, https, cors = (_clean(cells[-3]), _clean(cells[-2]),
                             _clean(cells[-1]))
        host = urlsplit(url).netloc
        entry = ApiEntry(name, url, description, auth, https, cors,
                         [category],
                         any(host == h or host.endswith("." + h)
                             for h in MARKETPLACE_HOSTS))
        key = canonical_key(url)
        old = entries.get(key)
        if old is None:
            entries[key] = entry
            continue
        stats["duplicates_merged"] += 1
        old.occurrences += 1
        if category not in old.categories:
            old.categories.append(category)
        if (old.auth, old.https, old.cors) != (auth, https, cors):
            stats["conflicts"] += 1  # vince la prima occorrenza, registrato
    result = sorted(entries.values(), key=lambda e: e.name.lower())
    stats["entries_unique"] = len(result)
    stats["marketplace_flagged"] = sum(e.marketplace for e in result)
    stats["auth_no_https_yes"] = sum(
        e.auth == "No" and e.https == "Yes" for e in result)
    return result, stats


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_manifest(root: Path | None = None) -> dict[str, Any]:
    base = root or fangbridge_root()
    return json.loads((base / MANIFEST_REL).read_text(encoding="utf-8"))


def verify_snapshot(root: Path | None = None) -> dict[str, Any]:
    """Hash+conteggi snapshot vs manifest. Offline, nessuna rete."""
    base = root or fangbridge_root()
    manifest = load_manifest(base)
    snapshot = base / manifest["snapshot_path"]
    digest = sha256_file(snapshot)
    entries, stats = parse_readme(snapshot.read_text(encoding="utf-8"))
    ok = (digest == manifest["snapshot_sha256"]
          and stats["entries_unique"] == manifest["counts"]["entries_unique"]
          and stats["categories"] == manifest["counts"]["categories"])
    return {"ok": ok, "sha256": digest, "expected_sha256":
            manifest["snapshot_sha256"], "counts": stats,
            "source_commit": manifest["source_commit"],
            "network_calls": 0, "activation": "gate_operator_per_item"}


def index_path() -> Path:
    explicit = os.environ.get("FANGBRIDGE_PUBLIC_APIS_INDEX", "").strip()
    if explicit:
        return Path(explicit).expanduser()
    return (Path.home() / ".local" / "state" / "fangbridge"
            / "public-apis" / "index.sqlite3")


def build_index(root: Path | None = None,
                db_path: Path | None = None) -> dict[str, Any]:
    base = root or fangbridge_root()
    manifest = load_manifest(base)
    snapshot = base / manifest["snapshot_path"]
    if sha256_file(snapshot) != manifest["snapshot_sha256"]:
        raise ValueError("snapshot hash mismatch: rebuild rifiutato")
    entries, stats = parse_readme(snapshot.read_text(encoding="utf-8"))
    target = db_path or index_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(target.parent, 0o700)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, suffix=".tmp")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        conn = sqlite3.connect(tmp)
        try:
            conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
            conn.execute(
                "CREATE VIRTUAL TABLE apis USING fts5("
                "name, description, category, auth, https, cors, "
                "url UNINDEXED, marketplace UNINDEXED)")
            conn.executemany(
                "INSERT INTO apis VALUES (?,?,?,?,?,?,?,?)",
                [(e.name, e.description, " ".join(e.categories), e.auth,
                  e.https, e.cors, e.url, int(e.marketplace))
                 for e in entries])
            conn.executemany("INSERT INTO meta VALUES (?,?)", [
                ("source_commit", manifest["source_commit"]),
                ("snapshot_sha256", manifest["snapshot_sha256"]),
                ("entries_unique", str(len(entries)))])
            conn.commit()
        finally:
            conn.close()
        os.chmod(tmp, 0o600)
        tmp.replace(target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return {"built": True, "index": str(target), "counts": stats,
            "network_calls": 0}


def _ensure_index(root: Path | None, db_path: Path | None) -> Path:
    target = db_path or index_path()
    manifest = load_manifest(root)
    fresh = False
    if target.exists():
        try:
            conn = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
            try:
                row = conn.execute(
                    "SELECT value FROM meta WHERE key='snapshot_sha256'"
                ).fetchone()
                fresh = bool(row) and row[0] == manifest["snapshot_sha256"]
            finally:
                conn.close()
        except sqlite3.Error:
            fresh = False
    if not fresh:
        build_index(root, target)
    return target


def search(query: str, *, root: Path | None = None,
           db_path: Path | None = None, limit: int = 10,
           auth: str | None = None, https: str | None = None,
           category: str | None = None) -> list[dict[str, Any]]:
    """Ricerca FTS5/BM25 offline. Restituisce candidati, mai chiamate."""
    tokens = _TOKEN.findall(query.lower())
    if not tokens:
        raise ValueError("query vuota")
    limit = max(1, min(limit, 50))
    target = _ensure_index(root, db_path)
    match = " AND ".join(f'"{t}"' for t in tokens)
    sql = ("SELECT name, description, category, auth, https, cors, url, "
           "marketplace, bm25(apis) AS rank FROM apis WHERE apis MATCH ?")
    params: list[object] = [match]
    if auth:
        sql += " AND auth = ?"
        params.append(auth)
    if https:
        sql += " AND https = ?"
        params.append(https)
    if category:
        sql += " AND category LIKE ?"
        params.append(f"%{category}%")
    sql += " ORDER BY rank LIMIT ?"
    params.append(limit)
    conn = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    return [{**dict(r), "marketplace": bool(r["marketplace"]),
             "activation": "gate_operator_per_item", "network_calls": 0}
            for r in rows]


def activation_gate(entry: dict[str, Any]) -> dict[str, Any]:
    """Checklist gate per-item: mai attivazione automatica da catalogo."""
    return {
        "name": entry.get("name"), "url": entry.get("url"),
        "state": "candidate_quarantine", "activated": False,
        "requires_operator_gate": True, "data_class": "PUBLIC only",
        "checklist": [
            "docs ufficiali provider: free tier reale e limiti",
            "carta richiesta? se si stop salvo deroga operator",
            "eleggibilita EU/IT e privacy/training verificati",
            "rate limit e ToS compatibili con caps shadow",
            "registrazione/chiave solo operator, secrets store 600",
            "adapter shadow PUBLIC con breaker/ledger, mai INTERNAL/SECRET",
        ],
        "network_calls": 0,
    }


def entry_dicts(entries: list[ApiEntry]) -> list[dict[str, Any]]:
    return [asdict(e) for e in entries]
