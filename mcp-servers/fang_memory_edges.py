#!/usr/bin/env python3
"""AgenticMemory edges SQLite — prototipo read-only (Fase 43, ADR 0007).

Tabella ``edges(subject,predicate,object,ts,provenance,
epistemic_status)`` nello stesso SQLite della memoria (o in una copia
di prototipo): niente motore KG esterno, niente LLM in estrazione.
Nodi: ``memory:<id>`` per le memorie, ``entity:<nome-normalizzato>``
per le entita'. Retrieval = FTS5 (seed) + espansione 1-2 hop sugli
archi ``mentions`` (memory -> entity -> memory), fusione RRF con
decadimento per hop e peso epistemico dichiarato.

Gate Fase 43: promozione solo se batte FTS5-solo su query reali di
operator; rollback = ``drop_edges`` (DROP TABLE) + revert del commit.
Il DB live non viene mai scritto dalla CLI senza ``--allow-live``
esplicito: il prototipo gira su copia.

Stdlib-only. RainEngine rinviato (ADR 0007): ts+provenance rendono
gli archi gia' compatibili con un futuro event log.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sqlite3
import statistics
import sys
import time

# Stato epistemico -> peso nel ranking (dichiarato, non probabilita').
EPISTEMIC_WEIGHTS = {
    "demonstrated": 1.0,
    "derived": 0.8,
    "analogy": 0.5,
    "conjecture": 0.3,
    "pasted_unverified": 0.2,
}

DDL = """
CREATE TABLE IF NOT EXISTS edges (
    id INTEGER PRIMARY KEY,
    subject TEXT NOT NULL,
    predicate TEXT NOT NULL,
    object TEXT NOT NULL,
    ts REAL NOT NULL,
    provenance TEXT NOT NULL,
    epistemic_status TEXT NOT NULL CHECK (epistemic_status IN
        ('demonstrated','derived','analogy','conjecture',
         'pasted_unverified')),
    UNIQUE (subject, predicate, object, provenance)
);
CREATE INDEX IF NOT EXISTS idx_edges_subject ON edges(subject);
CREATE INDEX IF NOT EXISTS idx_edges_object ON edges(object);
CREATE INDEX IF NOT EXISTS idx_edges_predicate ON edges(predicate);
"""

# Vocabolario di dominio dichiarato (estendibile dal chiamante):
# senza di esso l'estrazione regex perde i termini minuscoli reali.
DEFAULT_VOCAB = (
    "fangbridge", "codewhale", "engram", "deepseek", "openfang",
    "kaprekar", "sqlite", "fts5", "ollama", "tailscale", "sympy",
    "lean", "marimo", "ortools", "mcp", "tim", "deepseek-v4-pro",
    "openrouter", "github", "python", "rust", "embedding",
    "agenticmemory", "rainengine", "jamjet-engram",
)

_STOP = frozenset({
    "safe", "content", "test", "tests", "true", "false", "none",
    "null", "the", "and", "for", "with", "this", "that", "from",
    "bash", "command", "python3", "utente", "home", "deepseek/x",
})

_TOKEN = re.compile(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ0-9_.\-]{2,}")
_CAMEL = re.compile(r"\b(?:[A-Z][a-z0-9]+){2,}\b")
_ACRONYM = re.compile(r"\b[A-Z][A-Z0-9]{1,7}\b")
_SNAKE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
_ARROW = re.compile(r"([A-Za-zÀ-ÿ][\wÀ-ÿ .\-]{1,60}?)\s*(?:→|->)\s*"
                    r"([A-Za-zÀ-ÿ][\wÀ-ÿ .\-]{1,60})")


def normalize_entity(name: str) -> str:
    """Forma canonica nodo entita': minuscolo, spazi -> '-'."""
    return re.sub(r"[^a-z0-9à-ÿ]+", "-", name.strip().lower()).strip("-")


def extract_entities(text: str, vocab=DEFAULT_VOCAB,
                     cap: int = 12) -> list[str]:
    """Entita' candidate deterministiche (regex + vocabolario).

    Nessun LLM: CamelCase, acronimi, snake_case, termini di dominio.
    Restituisce nomi normalizzati unici, ordine di comparsa, max cap.
    """
    if not text:
        return []
    found: dict[str, int] = {}
    low = text.lower()
    for term in vocab:
        m = re.search(r"(?<![\w-])" + re.escape(term) + r"(?![\w-])", low)
        if m:
            found.setdefault(normalize_entity(term), m.start())
    for rx in (_CAMEL, _ACRONYM, _SNAKE):
        for m in rx.finditer(text):
            name = normalize_entity(m.group(0))
            if len(name) >= 3 and name not in _STOP:
                found.setdefault(name, m.start())
    ordered = sorted(found.items(), key=lambda kv: kv[1])
    return [name for name, _ in ordered[:cap]]


def edges_exist(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='edges'"
    ).fetchone()
    return row is not None


def ensure_edges(conn: sqlite3.Connection) -> dict:
    """Crea tabella+indici se assenti (idempotente)."""
    existed = edges_exist(conn)
    conn.executescript(DDL)
    conn.commit()
    return {"created": not existed, "edges": _count(conn)}


def drop_edges(conn: sqlite3.Connection) -> dict:
    """Rollback completo del prototipo: DROP TABLE edges."""
    n = _count(conn) if edges_exist(conn) else 0
    conn.execute("DROP TABLE IF EXISTS edges")
    conn.commit()
    return {"dropped_edges": n}


def _count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT count(*) FROM edges").fetchone()[0]


def add_edge(conn: sqlite3.Connection, subject: str, predicate: str,
             obj: str, provenance: str,
             epistemic_status: str = "derived",
             ts: float | None = None) -> bool:
    """Inserisce un arco validato; True se nuovo, False se duplicato."""
    if epistemic_status not in EPISTEMIC_WEIGHTS:
        raise ValueError(f"epistemic_status non valido: {epistemic_status}")
    for label, value in (("subject", subject), ("predicate", predicate),
                         ("object", obj), ("provenance", provenance)):
        if not value or not str(value).strip():
            raise ValueError(f"{label} vuoto")
    cur = conn.execute(
        "INSERT OR IGNORE INTO edges"
        "(subject,predicate,object,ts,provenance,epistemic_status)"
        " VALUES (?,?,?,?,?,?)",
        (subject.strip(), predicate.strip(), obj.strip(),
         time.time() if ts is None else float(ts),
         provenance.strip(), epistemic_status))
    return cur.rowcount > 0


def build_mentions(conn: sqlite3.Connection, vocab=DEFAULT_VOCAB,
                   cap_per_memory: int = 12) -> dict:
    """Archi mentions memory->entity (+ relates_to da frecce esplicite).

    Legge ``memories`` (deleted=0), scrive solo ``edges``. Provenance
    per-arco con id memoria: ogni arco e' tracciabile e rimovibile.
    """
    ensure_edges(conn)
    rows = conn.execute(
        "SELECT id, content, created_at FROM memories WHERE deleted=0"
    ).fetchall()
    added = entities = arrows = 0
    seen_entities: set[str] = set()
    for mid, content, created in rows:
        ts = float(created) if created else time.time()
        for name in extract_entities(content or "", vocab, cap_per_memory):
            seen_entities.add(name)
            if add_edge(conn, f"memory:{mid}", "mentions",
                        f"entity:{name}",
                        f"extract:mentions:v1:memory:{mid}",
                        "derived", ts):
                added += 1
        for m in _ARROW.finditer(content or ""):
            a, b = normalize_entity(m.group(1)), normalize_entity(m.group(2))
            if (a and b and a != b and len(a) >= 3 and len(b) >= 3
                    and add_edge(conn, f"entity:{a}", "relates_to",
                                 f"entity:{b}",
                                 f"extract:arrow:v1:memory:{mid}",
                                 "derived", ts)):
                arrows += 1
    conn.commit()
    entities = len(seen_entities)
    return {"memories_scanned": len(rows), "mention_edges_added": added,
            "arrow_edges_added": arrows, "distinct_entities": entities,
            "edges_total": _count(conn)}


def neighbors(conn: sqlite3.Connection, node: str, hops: int = 2,
              limit: int = 200) -> list[dict]:
    """BFS bidirezionale limitata (hops 1-2), peso epistemico minimo."""
    if hops not in (1, 2):
        raise ValueError("hops deve essere 1 o 2")
    if not edges_exist(conn):
        return []
    seen = {node: {"node": node, "hop": 0, "via": None, "weight": 1.0}}
    frontier = [node]
    for hop in range(1, hops + 1):
        nxt = []
        for cur in frontier:
            rows = conn.execute(
                "SELECT subject,predicate,object,epistemic_status"
                " FROM edges WHERE subject=? OR object=? LIMIT ?",
                (cur, cur, limit)).fetchall()
            for subj, pred, obj, epi in rows:
                other = obj if subj == cur else subj
                w = seen[cur]["weight"] * EPISTEMIC_WEIGHTS[epi] * 0.5
                if other not in seen or w > seen[other]["weight"]:
                    seen[other] = {"node": other, "hop": hop,
                                   "via": pred, "weight": round(w, 6)}
                    nxt.append(other)
                if len(seen) >= limit:
                    break
        frontier = nxt
        if not frontier or len(seen) >= limit:
            break
    out = [v for k, v in seen.items() if k != node]
    return sorted(out, key=lambda d: (d["hop"], -d["weight"], d["node"]))


def _fts_terms(query: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(query or "")
            if t.lower() not in _STOP]


def fts_search(conn: sqlite3.Connection, query: str,
               k: int = 10) -> list[dict]:
    """Baseline FTS5-solo: termini quotati OR, bm25, deleted=0."""
    terms = _fts_terms(query)
    if not terms:
        return []
    match = " OR ".join(f'"{t}"' for t in terms)
    rows = conn.execute(
        "SELECT m.id, bm25(memories_fts) AS rank FROM memories_fts"
        " JOIN memories m ON m.rowid = memories_fts.rowid"
        " WHERE memories_fts MATCH ? AND m.deleted=0"
        " ORDER BY rank LIMIT ?", (match, k)).fetchall()
    return [{"id": r[0], "fts_rank": i + 1, "bm25": r[1]}
            for i, r in enumerate(rows)]


def _bump_seed_neighbors(conn, seeds, degree, idf, hub_max, bump):
    """2 hop dai seed FTS: memory->entity->memory, peso IDF entita'."""
    seed_nodes = [f"memory:{s['id']}" for s in seeds[:10]]
    marks = ",".join("?" * len(seed_nodes))
    for seed_node, subj, entity in conn.execute(
            "SELECT e1.subject, e2.subject, e1.object FROM edges e1"
            " JOIN edges e2 ON e2.object=e1.object"
            " AND e2.predicate='mentions'"
            f" WHERE e1.subject IN ({marks})"
            " AND e1.predicate='mentions'", seed_nodes):
        if degree(entity) <= hub_max and subj.startswith("memory:") \
                and subj != seed_node:
            bump(subj[7:], idf(entity), 2)


def _graph_scores(conn, seeds, query, hops, vocab):
    """Punteggi grafo: id -> [score_idf, hop] (hub df>50 esclusi)."""
    total = conn.execute(
        "SELECT count(*) FROM memories WHERE deleted=0").fetchone()[0] or 1
    df: dict[str, int] = {}

    def degree(entity: str) -> int:
        if entity not in df:
            df[entity] = conn.execute(
                "SELECT count(*) FROM edges WHERE object=?"
                " AND predicate='mentions'", (entity,)).fetchone()[0]
        return df[entity]

    hub_max = 50

    def idf(entity: str) -> float:
        return math.log(1.0 + total / max(degree(entity), 1))

    graph: dict[str, list] = {}  # id -> [score, hop]

    def bump(mid: str, value: float, hop: int) -> None:
        cur = graph.setdefault(mid, [0.0, hop])
        cur[0] += value
        cur[1] = min(cur[1], hop)

    for entity in (f"entity:{n}" for n in extract_entities(query, vocab)):
        if degree(entity) <= hub_max:
            for (subj,) in conn.execute(
                    "SELECT subject FROM edges WHERE object=?"
                    " AND predicate='mentions'", (entity,)):
                if subj.startswith("memory:"):
                    bump(subj[7:], 2.0 * idf(entity), 1)
    if hops == 2 and seeds:
        _bump_seed_neighbors(conn, seeds, degree, idf, hub_max, bump)
    return sorted(graph.items(), key=lambda kv: (-kv[1][0], kv[0]))[:50]


def search_expanded(conn: sqlite3.Connection, query: str, k: int = 10,
                    hops: int = 2, vocab=DEFAULT_VOCAB) -> list[dict]:
    """FTS5 seed + espansione edges 1-2 hop, fusione RRF dichiarata.

    Lista grafo: memorie a 2 hop dai seed (memory->entity->memory) e
    a 1 hop dalle entita' della query, punteggio = somma IDF
    log(1+N/df) delle entita' condivise; entita' hub (df>50) escluse
    dall'espansione (engram/deepseek/mcp sul corpus live collegano
    tutto con tutto: misurato Fase 43, recall crollava). Fusione
    score = 1/(60+fts_rank) + 0.5/(60+graph_rank): la lista grafo e'
    piu' rumorosa, peso dimezzato dichiarato. Output deduplicato per
    contenuto normalizzato. Senza edges: FTS5-solo onesto.
    """
    if hops not in (1, 2):
        raise ValueError("hops deve essere 1 o 2")
    seeds = fts_search(conn, query, k=max(k * 3, k))
    scores: dict[str, dict] = {}
    for s in seeds:
        scores[s["id"]] = {"id": s["id"], "score": 1.0 / (60 + s["fts_rank"]),
                           "sources": ["fts"], "hop": 0}
    if edges_exist(conn):
        ranked = _graph_scores(conn, seeds, query, hops, vocab)
        for graph_rank, (mid, (weight, hop)) in enumerate(ranked, 1):
            entry = scores.setdefault(
                mid, {"id": mid, "score": 0.0, "sources": [], "hop": hop})
            entry["score"] += 0.5 / (60 + graph_rank)
            entry["graph_weight"] = round(weight, 6)
            if "edges" not in entry["sources"]:
                entry["sources"].append("edges")
            if entry["sources"] == ["edges"]:
                entry["hop"] = hop
    out = sorted(scores.values(), key=lambda d: (-d["score"], d["id"]))
    return _dedupe_by_content(conn, out, k)


def _dedupe_by_content(conn, ranked: list[dict], k: int) -> list[dict]:
    """Dedupe per contenuto normalizzato (corpus live: duplicati)."""
    deduped, seen_content, contents = [], set(), {}
    if ranked:
        marks = ",".join("?" * len(ranked))
        contents = dict(conn.execute(
            f"SELECT id, lower(trim(content)) FROM memories"
            f" WHERE id IN ({marks})", [e["id"] for e in ranked]))
    for e in ranked:
        key = contents.get(e["id"], e["id"])
        if key in seen_content:
            continue
        seen_content.add(key)
        e["score"] = round(e["score"], 8)
        deduped.append(e)
        if len(deduped) >= k:
            break
    return deduped


def stats(conn: sqlite3.Connection) -> dict:
    if not edges_exist(conn):
        return {"edges_table": "absent", "edges": 0,
                "hint": "prototipo non costruito su questo DB (Fase 43)"}
    by_pred = dict(conn.execute(
        "SELECT predicate,count(*) FROM edges GROUP BY predicate"))
    by_epi = dict(conn.execute(
        "SELECT epistemic_status,count(*) FROM edges"
        " GROUP BY epistemic_status"))
    nodes = conn.execute(
        "SELECT count(*) FROM (SELECT subject AS n FROM edges"
        " UNION SELECT object FROM edges)").fetchone()[0]
    return {"edges_table": "present", "edges": _count(conn),
            "nodes": nodes, "by_predicate": by_pred,
            "by_epistemic_status": by_epi}


def bench_known_item(conn: sqlite3.Connection, sample: int = 200,
                     seed: int = 43, vocab=DEFAULT_VOCAB) -> dict:
    """Known-item recall con termine-entita' mascherato (metodo dichiarato).

    Per memorie reali distinte (len>=60, >=1 entita', >=4 parole):
    query = 4 parole piu' rare del contenuto esclusi i token-entita';
    rilevante = la memoria stessa. Misura se l'espansione edges
    recupera la sorgente meglio del solo FTS5. NON e' una misura su
    query reali di operator (gate separato, ADR 0007).
    """
    import collections
    import random
    rows = conn.execute(
        "SELECT id, content FROM memories WHERE deleted=0"
        " AND length(content)>=60").fetchall()
    seen_content, uniq = set(), []
    for mid, content in rows:
        if content not in seen_content:
            seen_content.add(content)
            uniq.append((mid, content))
    df: collections.Counter = collections.Counter()
    words_of = {}
    for mid, content in uniq:
        ws = [w.lower() for w in _TOKEN.findall(content or "")]
        words_of[mid] = ws
        df.update(set(ws))
    cases = []
    for mid, content in uniq:
        ents = extract_entities(content or "", vocab)
        if not ents:
            continue
        ent_tokens = {t for e in ents for t in e.split("-")}
        cand = [w for w in set(words_of[mid])
                if w not in ent_tokens and w not in _STOP and len(w) >= 4]
        if len(cand) < 4:
            continue
        cand.sort(key=lambda w: (df[w], w))
        cases.append((mid, " ".join(cand[:4])))
    random.Random(seed).shuffle(cases)
    cases = cases[:sample]
    res = {"cases": len(cases), "method": "known-item masked-entity",
           "seed": seed}
    for label, fn in (("fts", lambda q: fts_search(conn, q, k=10)),
                      ("expanded", lambda q: search_expanded(conn, q, k=10))):
        hits5 = hits10 = 0
        lat = []
        for mid, query in cases:
            t0 = time.perf_counter()
            got = [r["id"] for r in fn(query)]
            lat.append((time.perf_counter() - t0) * 1000)
            hits5 += mid in got[:5]
            hits10 += mid in got[:10]
        n = max(len(cases), 1)
        res[label] = {"recall@5": round(hits5 / n, 4),
                      "recall@10": round(hits10 / n, 4),
                      "median_ms": round(statistics.median(lat), 3) if lat else None}
    return res


def _connect(path: str, readonly: bool = False) -> sqlite3.Connection:
    if readonly:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    return sqlite3.connect(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", required=True, help="path SQLite (copia prototipo)")
    ap.add_argument("--allow-live", action="store_true",
                    help="consenti scrittura sul DB live data/memory.db")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stats")
    sub.add_parser("build")
    sub.add_parser("drop")
    p = sub.add_parser("search")
    p.add_argument("query")
    p.add_argument("-k", type=int, default=10)
    p = sub.add_parser("neighbors")
    p.add_argument("node")
    p.add_argument("--hops", type=int, default=2)
    p = sub.add_parser("bench")
    p.add_argument("--sample", type=int, default=200)
    args = ap.parse_args(argv)
    live = os.path.expanduser("~/.deepseek/data/memory.db")
    writing = args.cmd in ("build", "drop")
    if writing and os.path.abspath(args.db) == live and not args.allow_live:
        print(json.dumps({"error": "rifiutato: DB live senza --allow-live;"
                          " usare una copia (prototipo Fase 43)"}))
        return 2
    conn = _connect(args.db, readonly=not writing)
    try:
        if args.cmd == "stats":
            out = stats(conn)
        elif args.cmd == "build":
            out = build_mentions(conn)
        elif args.cmd == "drop":
            out = drop_edges(conn)
        elif args.cmd == "search":
            out = {"fts": fts_search(conn, args.query, args.k),
                   "expanded": search_expanded(conn, args.query, args.k)}
        elif args.cmd == "neighbors":
            out = neighbors(conn, args.node, hops=args.hops)
        else:
            out = bench_known_item(conn, sample=args.sample)
    finally:
        conn.close()
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
