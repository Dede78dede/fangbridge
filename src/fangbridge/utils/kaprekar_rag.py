"""FangBridge RAG simbolico Kaprekar — Fase 45 (roadmap report 51).

Retrieval locale **read-only** sul corpus Kaprekar disponibile su local-host
(``~/kaprekar1``: archivio strutturato JSON F4.6 + documentazione
Markdown selezionata). Baseline stdlib: SQLite FTS5 (BM25 con pesi per
colonna) + indice simboli (ID, costanti, formule, identificatori) +
stemming leggero italiano. Nessun vettore: ``sqlite-vec`` e' assente su
local-host e un embedding reale richiederebbe runtime/modello pesanti su
RAM 3,4 GiB; i vettori si adottano solo se battono questa baseline a
parita' di gate (docs/65, ADR 0014).

Principi epistemici (vincolanti):

- ogni risultato porta **citazione** (file, chunk id, sezione/heading,
  righe o ID archivio, ``source_ids`` risolti in riferimenti) e
  **stato epistemico** (``status`` + ``proof_status`` dell'archivio;
  per il testo Markdown non classificato:
  ``unclassified_document_text`` / ``not_stated_in_chunk``, mai
  promosso a verificato per inferenza);
- retrieval soltanto: nessuna generazione, nessuna sintesi che possa
  far sembrare dimostrato cio' che e' ``claimed``/``speculative``;
- corpus mai scritto: indice in memoria (o file materializzato solo
  da CLI esplicita e poi aperto ``mode=ro``), query ``query_only``.

Chunking: un chunk per entry dell'archivio (definizione/teorema/
corollario/ipotesi/metrica/tabella/connessione/riferimento: l'unita'
teorema/formula naturale del corpus) e chunk Markdown per heading,
spezzati per paragrafi oltre ~1600 caratteri, con heading path e
intervallo righe per la citazione.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import unicodedata
from pathlib import Path

SCHEMA = "fangbridge.kaprekar-rag/1"
MANIFEST_SCHEMA = "fangbridge.kaprekar-rag-manifest/1"
DEFAULT_CORPUS = "~/kaprekar1"
ARCHIVE_REL = ("packages/unified/kaprekar_unified/archive/data/"
               "kaprekar_archive_0.3.0.json")
# Selezione corpus dichiarata nel manifest: documenti correnti +
# archivio strutturato. Esclusi history/ (superati) e conversazioni/
# (schede derivate da chat, rischio epistemico) finche' non etichettati.
INCLUDE_GLOBS = ("README.md", "docs/*.md", "docs/archive/*.md",
                 "docs/frontier/*.md")
EXCLUDED = (
    {"path": "docs/history/", "reason": "documenti superati/changelog"},
    {"path": "docs/conversazioni/",
     "reason": "schede derivate da conversazioni, stato epistemico "
               "non etichettato per chunk"},
    {"path": "docs/frontier/source-artifact/",
     "reason": "artefatti/report generati, non corpus primario"},
    {"path": "packages/unified/kaprekar_unified/archive/data/"
             "kaprekar_archive_0.2.0.json",
     "reason": "seed preservato, duplicato della 0.3.0 indicizzata"},
)
ARCHIVE_SECTIONS = (
    "definitions", "theorems", "corollaries", "hypotheses",
    "assumptions", "metrics", "tables", "connections", "references",
)
_KIND_BOOST = {"theorem": 1.0, "definition": 1.0, "metric": 0.6,
               "corollary": 0.6, "hypothesis": 0.6, "assumption": 0.4,
               "table": 0.4, "connection": 0.3, "reference": 0.2,
               "document": 0.0}
_STOPWORDS = frozenset([
    'il', 'lo', 'la', 'i', 'gli', 'le', 'un', 'uno',
    'una', 'di', 'a', 'da', 'in', 'con', 'su', 'per',
    'tra', 'fra', 'che', 'e', 'o', 'del', 'dello', 'della',
    'dei', 'degli', 'delle', 'nel', 'nello', 'nella', 'nei', 'negli',
    'nelle', 'al', 'allo', 'alla', 'ai', 'agli', 'alle', 'dal',
    'dallo', 'dalla', 'come', 'cosa', 'quale', 'quali', 'quando', 'dove',
    'perche', 'perché', 'chi', 'quanto', 'quanta', 'quanti', 'quante', 'essere',
    'sono', 'stato', 'stata', 'stati', 'viene', 'vengono', 'the', 'of',
    'and', 'or', 'to', 'is', 'are', 'what', 'which', 'how',
    'when', 'where', 'why', 'kaprekar',])
# "kaprekar" e' stopword di dominio: presente ovunque, zero segnale.
_SUFFIXES = (
    "amente", "azioni", "azione", "abilita", "ibilita", "amente",
    "anze", "anza", "enze", "enza", "iche", "ichi", "ica", "ico",
    "ice", "ici", "ismo", "ista", "iste", "isti", "ando", "endo",
    "are", "ere", "ire", "ato", "ata", "ati", "ate", "uto", "uta",
    "ito", "ita", "iti", "ete", "ono", "ano", "ita'", "ita", "ing",
    "ed", "es")
_WORD_RE = re.compile(r"[a-z0-9àèéìòù_]+")
_ID_RE = re.compile(r"\b[A-Z][A-Z0-9]+(?:-[A-Z0-9]+)+\b")
_NUM_RE = re.compile(r"\b\d{3,}\b")
_IDENT_RE = re.compile(r"\b[a-z]+_\d+\b|\b[A-Z]_[A-Za-z]\b")
_FORMULA_RE = re.compile(r"\$\$?([^$]{1,80})\$\$?|`([^`]{1,80})`")
_GREEK = "φπμλσθΔΩ"


def corpus_root(explicit: str | None = None) -> Path:
    raw = explicit or os.environ.get("FANGBRIDGE_KAPREKAR_CORPUS") \
        or DEFAULT_CORPUS
    return Path(raw).expanduser()


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def stem(word: str) -> str:
    """Stemming leggero italiano/inglese, deterministico."""
    w = _normalize(word)
    if len(w) <= 4 or w.isdigit():
        return w
    for suf in _SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            w = w[: -len(suf)]
            break
    if len(w) > 4 and w[-1] in "aeio":
        w = w[:-1]
    return w


def _formula_symbols(text: str) -> set[str]:
    found: set[str] = set()
    for formula, code in _FORMULA_RE.findall(text):
        inner = (formula or code).strip().lower()
        if inner:
            found.add(re.sub(r"\s+", "", inner)[:60])
            for tok in _WORD_RE.findall(inner):
                if len(tok) >= 2:
                    found.add(tok)
    return found


def extract_symbols(text: str) -> list[str]:
    """Simboli matematici/identificatori normalizzati, ordinati."""
    found: set[str] = set()
    for match in _ID_RE.findall(text):
        found.add(match.lower())
        for part in match.lower().split("-"):
            if len(part) >= 2:
                found.add(part)
    for match in re.findall(r"\b[A-Z]{2,}\b", text):
        found.add(match.lower())
    for match in _NUM_RE.findall(text):
        found.add(match)
    for match in _IDENT_RE.findall(text):
        found.add(match.lower())
    found.update(_formula_symbols(text))
    for char in _GREEK:
        if char in text:
            found.add(char)
    return sorted(found)


def _terms(query: str) -> list[str]:
    terms = []
    for tok in _WORD_RE.findall(_normalize(query)):
        if tok in _STOPWORDS or len(tok) < 2:
            continue
        if tok not in terms:
            terms.append(tok)
    return terms[:24]


def _expanded(text: str) -> str:
    """Testo + stemmi: la colonna FTS matcha anche le varianti."""
    stems = {stem(tok) for tok in _WORD_RE.findall(_normalize(text))
             if len(tok) >= 3}
    return text + " " + " ".join(sorted(stems))


# ---------------------------------------------------------------- manifest

def build_manifest(root: Path | None = None) -> dict:
    """Manifest del corpus: file inclusi/esclusi, hash, conteggi."""
    root = root or corpus_root()
    files = []
    seen: set[Path] = set()
    for pattern in INCLUDE_GLOBS:
        for path in sorted(root.glob(pattern)):
            if path in seen or not path.is_file():
                continue
            seen.add(path)
            data = path.read_bytes()
            files.append({
                "path": str(path.relative_to(root)),
                "kind": "markdown",
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })
    archive = root / ARCHIVE_REL
    if archive.is_file():
        data = archive.read_bytes()
        files.append({
            "path": ARCHIVE_REL, "kind": "archive_json",
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    files.sort(key=lambda f: str(f["path"]))
    aggregate = hashlib.sha256(
        "".join(str(f["sha256"]) for f in files).encode()).hexdigest()
    return {
        "schema": MANIFEST_SCHEMA,
        "corpus_root": str(root),
        "available": bool(files) and archive.is_file(),
        "files": files,
        "file_count": len(files),
        "total_bytes": sum(int(str(f["bytes"])) for f in files),
        "aggregate_sha256": aggregate,
        "excluded": [dict(e) for e in EXCLUDED],
        "epistemic_rule": "status/proof_status sempre riportati; "
                          "Markdown non classificato mai promosso",
    }


# ---------------------------------------------------------------- chunking

def _archive_body(entry: dict, section: str) -> str:
    if section == "references":
        return " ".join(str(entry.get(k)) for k in
                        ("authors", "year", "source", "notes")
                        if entry.get(k))
    parts = [str(entry.get(k)) for k in
             ("statement", "description", "interpretation", "notes",
              "relation", "computational_target") if entry.get(k)]
    if entry.get("value") is not None:
        parts.append(f"value {entry['value']}")
    if entry.get("rows"):
        parts.append(json.dumps(entry["rows"], ensure_ascii=False))
    return " ".join(parts)


def _archive_chunks(root: Path) -> list[dict]:
    archive = root / ARCHIVE_REL
    if not archive.is_file():
        return []
    data = json.loads(archive.read_text(encoding="utf-8"))
    refs = {r["id"]: r for r in data.get("references", [])}

    def citation(entry: dict) -> dict:
        sources = []
        for sid in entry.get("source_ids", []) or []:
            ref = refs.get(sid)
            if ref:
                sources.append({
                    "id": sid, "title": ref.get("title"),
                    "authors": ref.get("authors"),
                    "year": ref.get("year"),
                    "source": ref.get("source"),
                    "status": ref.get("status")})
            else:
                sources.append({"id": sid, "status": "unresolved"})
        return {"file": ARCHIVE_REL, "chunk_id": entry.get("id"),
                "section": entry.get("section"),
                "source_ids": list(entry.get("source_ids", []) or []),
                "sources": sources}

    chunks = []
    for section in ARCHIVE_SECTIONS:
        for entry in data.get(section, []) or []:
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            kind = entry.get("kind") or section.rstrip("s")
            title = entry.get("title") or entry.get("name") or entry["id"]
            if section == "connections":
                title = (f"{entry.get('source_label', '')} -> "
                         f"{entry.get('target_label', '')}")
            body = _archive_body(entry, section)
            tags = " ".join(entry.get("tags", []) or [])
            text = f"{entry['id']} {title} {body} {tags}"
            chunks.append({
                "chunk_id": entry["id"], "kind": kind, "title": title,
                "body": body, "symbols": extract_symbols(text),
                "epistemic_status": entry.get("status") or "unstated",
                "proof_status": entry.get("proof_status")
                or ("not_applicable_reference"
                    if section == "references" else "not_stated"),
                "citation": citation(entry),
            })
    for i, direction in enumerate(data.get("future_directions", []) or []):
        chunks.append({
            "chunk_id": f"FUTURE-{i + 1}", "kind": "future_direction",
            "title": "Direzione futura", "body": str(direction),
            "symbols": extract_symbols(str(direction)),
            "epistemic_status": "speculative",
            "proof_status": "not_stated",
            "citation": {"file": ARCHIVE_REL,
                         "chunk_id": f"FUTURE-{i + 1}",
                         "section": "future_directions",
                         "source_ids": [], "sources": []},
        })
    return chunks


def _split_section(text: str, start: int) -> list[tuple[int, str]]:
    """Spezza per paragrafi oltre ~1600 caratteri, con riga iniziale."""
    parts: list[tuple[int, str]] = []; buf: list[str] = []; buf_start = start
    offset = start
    for para in re.split(r"\n\s*\n", text):
        if buf and sum(len(p) for p in buf) + len(para) > 1600:
            parts.append((buf_start, "\n\n".join(buf)))
            buf, buf_start = [], offset
        buf.append(para)
        offset += para.count("\n") + 2
    if buf:
        parts.append((buf_start, "\n\n".join(buf)))
    return parts


def _markdown_chunks(root: Path, manifest: dict) -> list[dict]:
    chunks = []
    for info in manifest["files"]:
        if info["kind"] != "markdown":
            continue
        rel = info["path"]
        lines = (root / rel).read_text(encoding="utf-8",
                                       errors="replace").splitlines()
        # Sezioni per heading, con heading path e intervallo righe.
        sections: list[tuple[str, int, list[str]]] = []
        heading_path: list[str] = []
        current_title, current_start = rel, 1; current: list[str] = []
        for lineno, line in enumerate(lines, start=1):
            match = re.match(r"^(#{1,4})\s+(.*)$", line)
            if match:
                if current:
                    sections.append((current_title, current_start, current))
                level = len(match.group(1))
                heading_path = heading_path[: level - 1] + \
                    [match.group(2).strip()]
                current_title = " > ".join(heading_path)
                current_start, current = lineno, [line]
            else:
                current.append(line)
        if current:
            sections.append((current_title, current_start, current))
        for title, start, sec_lines in sections:
            text = "\n".join(sec_lines).strip()
            if len(text) < 40:
                continue
            parts = _split_section(text, start)
            for part_start, part in parts:
                chunk_id = (f"MD:{rel}#{_normalize(title)[:48]}"
                            f":{part_start}")
                chunks.append({
                    "chunk_id": chunk_id, "kind": "document",
                    "title": title, "body": part,
                    "symbols": extract_symbols(part),
                    "epistemic_status": "unclassified_document_text",
                    "proof_status": "not_stated_in_chunk",
                    "citation": {
                        "file": rel, "chunk_id": chunk_id,
                        "section": title,
                        "lines": [part_start,
                                  part_start + part.count("\n")],
                        "source_ids": [], "sources": []},
                })
    return chunks


def load_chunks(root: Path | None = None) -> tuple[dict, list[dict]]:
    root = root or corpus_root()
    manifest = build_manifest(root)
    chunks = _archive_chunks(root) + _markdown_chunks(root, manifest)
    manifest["chunk_count"] = len(chunks)
    by_kind: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for chunk in chunks:
        by_kind[chunk["kind"]] = by_kind.get(chunk["kind"], 0) + 1
        by_status[chunk["epistemic_status"]] = \
            by_status.get(chunk["epistemic_status"], 0) + 1
    manifest["chunks_by_kind"] = by_kind
    manifest["chunks_by_epistemic_status"] = by_status
    return manifest, chunks


# ---------------------------------------------------------------- index

def build_index(chunks: list[dict],
                db_path: str | None = None) -> sqlite3.Connection:
    """Indice FTS5+simboli. In memoria se db_path None (default)."""
    con = sqlite3.connect(db_path or ":memory:")
    con.executescript(
        "CREATE TABLE chunks(chunk_id TEXT PRIMARY KEY, kind TEXT, "
        "title TEXT, body TEXT, symbols TEXT, epistemic_status TEXT, "
        "proof_status TEXT, citation TEXT);"
        "CREATE VIRTUAL TABLE chunks_fts USING fts5("
        "title, symbols, body, content='chunks', content_rowid='rowid', "
        "tokenize='unicode61 remove_diacritics 2');"
        "CREATE TABLE symbols(symbol TEXT, chunk_id TEXT);"
        "CREATE INDEX symbols_idx ON symbols(symbol);")
    for chunk in chunks:
        symbols_text = " ".join(chunk["symbols"])
        cur = con.execute(
            "INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?)",
            (chunk["chunk_id"], chunk["kind"], chunk["title"],
             chunk["body"], symbols_text, chunk["epistemic_status"],
             chunk["proof_status"],
             json.dumps(chunk["citation"], ensure_ascii=False)))
        con.execute(
            "INSERT INTO chunks_fts(rowid, title, symbols, body) "
            "VALUES (?,?,?,?)",
            (cur.lastrowid, _expanded(chunk["title"]), symbols_text,
             _expanded(chunk["body"])))
        con.executemany(
            "INSERT INTO symbols VALUES (?,?)",
            [(s, chunk["chunk_id"]) for s in chunk["symbols"]])
    con.commit()
    con.execute("PRAGMA query_only=ON")
    return con


def _symbol_boost(chunk_id, kind, title, symbols_text, query, terms,
                  query_symbols):
    """Boost dichiarati: simboli esatti, titolo, kind, ID esatto."""
    chunk_symbols = set(symbols_text.split())
    matched = [s for s in query_symbols if s in chunk_symbols]
    boost = 3.0 * min(len(matched), 3)
    boost += 1.5 * len({stem(t) for t in terms}
                       & {stem(t) for t in _terms(title)})
    boost += _KIND_BOOST.get(kind, 0.0)
    if chunk_id.lower() in query.lower():
        boost += 10.0
    return boost, matched


def _validate_search(query: object, limit: object, mode: object) -> None:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query vuota")
    if not isinstance(limit,int) or not 1 <= limit <= 20:
        raise ValueError("limit fuori range 1..20")
    if mode not in ("fts5_symbols", "fts5_plain"):
        raise ValueError("mode non supportato")


class KaprekarRAG:
    """Retrieval read-only, indice in memoria costruito una volta."""

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root).expanduser() if root else corpus_root()
        t0 = time.time()
        self.manifest, chunks = load_chunks(self.root)
        self._con = build_index(chunks) if chunks else None
        self.build_ms = round((time.time() - t0) * 1000, 1)

    @property
    def available(self) -> bool:
        return self._con is not None and self.manifest["available"]

    def status(self) -> dict:
        return {
            "schema": SCHEMA, "available": self.available,
            "corpus_root": str(self.root),
            "index_mode": "memory_readonly_corpus",
            "backend": "sqlite_fts5+symbols+stem_it",
            "vectors": "not_adopted_sqlite_vec_absent_baseline_first",
            "build_ms": self.build_ms,
            "file_count": self.manifest["file_count"],
            "chunk_count": self.manifest.get("chunk_count", 0),
            "chunks_by_kind": self.manifest.get("chunks_by_kind", {}),
            "chunks_by_epistemic_status":
                self.manifest.get("chunks_by_epistemic_status", {}),
            "aggregate_sha256": self.manifest["aggregate_sha256"],
            "epistemic_status": "retrieval_only_no_generation",
        }

    def search(self, query: str, limit: int = 5,
               kind: str | None = None,
               epistemic_status: str | None = None,
               mode: str = "fts5_symbols") -> dict:
        _validate_search(query, limit, mode)
        if not self.available:
            return {"schema": SCHEMA, "error": "corpus_unavailable",
                    "detail": f"corpus assente o incompleto: {self.root}",
                    "epistemic_status": "no_result_produced",
                    "results": []}
        terms = _terms(query)
        query_symbols = extract_symbols(query)
        if not terms and not query_symbols:
            raise ValueError("query senza termini ricercabili")
        if mode == "fts5_plain":
            fts_terms = terms
        else:
            fts_terms = list(dict.fromkeys(
                terms + [stem(t) for t in terms] + query_symbols))
        fts_query = " OR ".join(
            '"' + t.replace('"', "") + '"' for t in fts_terms)
        sql = ("SELECT c.chunk_id, c.kind, c.title, c.body, c.symbols, "
               "c.epistemic_status, c.proof_status, c.citation, "
               "bm25(chunks_fts, 8.0, 6.0, 1.0) AS rank "
               "FROM chunks_fts JOIN chunks c "
               "ON c.rowid = chunks_fts.rowid "
               "WHERE chunks_fts MATCH ?")
        params: list = [fts_query]
        if kind:
            sql += " AND c.kind = ?"
            params.append(kind)
        if epistemic_status:
            sql += " AND c.epistemic_status = ?"
            params.append(epistemic_status)
        sql += " ORDER BY rank LIMIT 60"
        if self._con is None:
            raise RuntimeError("kaprekar index not open")
        rows = self._con.execute(sql, params).fetchall()
        # BM25 grezzo ha scala variabile per query: normalizzato 0..10
        # cosi' boost simboli/titolo/kind hanno peso stabile e dichiarato.
        raws = [-float(r[8]) for r in rows]
        lo, hi = (min(raws), max(raws)) if raws else (0.0, 0.0)
        results = []
        for (chunk_id, ckind, title, body, symbols_text, estatus,
             pstatus, citation, rank) in rows:
            score = (10.0 * (-float(rank) - lo) / (hi - lo)
                     if hi > lo else 10.0)
            matched_symbols = []
            if mode == "fts5_symbols":
                boost, matched_symbols = _symbol_boost(
                    chunk_id, ckind, title, symbols_text, query,
                    terms, query_symbols)
                score += boost
            snippet = re.sub(r"\s+", " ", body).strip()[:420]
            results.append({
                "chunk_id": chunk_id, "kind": ckind, "title": title,
                "snippet": snippet, "score": round(score, 4),
                "matched_symbols": matched_symbols,
                "epistemic_status": estatus, "proof_status": pstatus,
                "citation": json.loads(citation),
            })
        results.sort(key=lambda r: -r["score"])
        return {
            "schema": SCHEMA, "query": query, "mode": mode,
            "terms": terms, "query_symbols": query_symbols,
            "count": min(len(results), int(limit)),
            "results": results[: int(limit)],
            "epistemic_status": "retrieval_only_citations_and_status_"
                                "per_result",
            "note": "stato epistemico per risultato: claimed/"
                    "speculative/unclassified non sono verificati",
        }


_RAG: KaprekarRAG | None = None


def get_rag() -> KaprekarRAG:
    global _RAG
    if _RAG is None:
        _RAG = KaprekarRAG()
    return _RAG


def evaluate(rag: KaprekarRAG, cases: list[dict],
             mode: str = "fts5_symbols", k: int = 5) -> dict:
    """Recall@k: frazione query con un chunk accettabile in top-k."""
    hits, details = 0, []
    t0 = time.time()
    for case in cases:
        out = rag.search(case["query"], limit=k, mode=mode)
        got = [r["chunk_id"] for r in out["results"]]
        acceptable = case["acceptable"]
        hit = any(g in acceptable for g in got)
        hits += hit
        details.append({"id": case["id"], "hit": hit,
                        "acceptable": acceptable, "got": got})
    return {
        "mode": mode, "k": k, "cases": len(cases), "hits": hits,
        "recall_at_k": round(hits / len(cases), 4) if cases else 0.0,
        "latency_ms_total": round((time.time() - t0) * 1000, 1),
        "details": details,
    }
