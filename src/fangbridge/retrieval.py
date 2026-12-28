"""Fase63 retrieval leggero: FTS5 baseline + embed/rerank provider free.

Solo stdlib. Classe dati fail-closed: SECRET mai remoto, provider trial
public-only. Segreti letti dai processi per nome env, mai loggati.
"""
from __future__ import annotations

import contextlib
import json
import math
import os
import re
import sqlite3
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Callable

Transport = Callable[[str, dict[str, Any], dict[str, str], float], tuple[int, dict[str, Any]]]


class DataClass(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    SECRET = "secret"


@dataclass(frozen=True, slots=True)
class Doc:
    doc_id: str
    text: str


@dataclass(frozen=True, slots=True)
class Query:
    query_id: str
    text: str
    relevant: frozenset[str]


@dataclass(frozen=True, slots=True)
class BenchResult:
    name: str
    recall_at_5: float
    recall_at_10: float
    mrr: float
    latency_ms: float
    calls: int
    status: str
    detail: str = ""


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class Fts5Index:
    """Indice FTS5 in-memory, baseline locale senza rete/daemon."""

    def __init__(self, docs: list[Doc]) -> None:
        self._db = sqlite3.connect(":memory:")
        self._db.execute("CREATE VIRTUAL TABLE docs USING fts5(doc_id UNINDEXED, text)")
        self._db.executemany("INSERT INTO docs VALUES (?,?)", [(d.doc_id, d.text) for d in docs])

    def search(self, query: str, k: int = 10) -> list[str]:
        terms = _tokens(query)
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        rows = self._db.execute(
            "SELECT doc_id FROM docs WHERE docs MATCH ? ORDER BY bm25(docs) LIMIT ?",
            (match, k),
        ).fetchall()
        return [str(r[0]) for r in rows]


def metrics(rankings: dict[str, list[str]], queries: list[Query]) -> tuple[float, float, float]:
    def recall(k: int) -> float:
        vals = []
        for q in queries:
            hit = len(set(rankings.get(q.query_id, [])[:k]) & q.relevant)
            vals.append(hit / len(q.relevant) if q.relevant else 0.0)
        return sum(vals) / len(vals) if vals else 0.0

    rr = []
    for q in queries:
        rank = next((i + 1 for i, d in enumerate(rankings.get(q.query_id, [])) if d in q.relevant), None)
        rr.append(1.0 / rank if rank else 0.0)
    return recall(5), recall(10), (sum(rr) / len(rr) if rr else 0.0)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def rank_by_embedding(docs: list[Doc], doc_vecs: list[list[float]],
                      query_vec: list[float], k: int = 10) -> list[str]:
    scored = sorted(zip((d.doc_id for d in docs), doc_vecs),
                    key=lambda p: cosine(query_vec, p[1]), reverse=True)
    return [doc_id for doc_id, _ in scored[:k]]


def http_transport(url: str, payload: dict[str, Any], headers: dict[str, str],
                   timeout: float) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "curl/8.5.0", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode() or "{}")
        except Exception:
            body = {}
        return exc.code, body


class ProviderError(RuntimeError):
    def __init__(self, provider: str, status: int | None, detail: str) -> None:
        super().__init__(f"{provider} status={status} {detail}")
        self.provider, self.status, self.detail = provider, status, detail


def _guard(data_class: DataClass) -> None:
    if data_class is not DataClass.PUBLIC:
        raise ProviderError("policy", None, f"trial public-only, rifiutato {data_class.value}")


def _key(env_name: str, provider: str) -> str:
    value = os.environ.get(env_name, "")
    if not value:
        raise ProviderError(provider, None, f"env {env_name} assente")
    return value


class CohereRetrieval:
    name = "cohere"
    embed_model = "embed-multilingual-v3.0"
    rerank_model = "rerank-multilingual-v3.0"

    def __init__(self, transport: Transport = http_transport, timeout: float = 30.0) -> None:
        self.transport, self.timeout, self.calls = transport, timeout, 0

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        status, body = self.transport(
            f"https://api.cohere.com/v2/{path}", payload,
            {"Authorization": f"Bearer {_key('COHERE_API_KEY', self.name)}"}, self.timeout)
        if status != 200:
            raise ProviderError(self.name, status, str(body.get("message", ""))[:120])
        return body

    def embed(self, texts: list[str], input_type: str,
              data_class: DataClass = DataClass.PUBLIC) -> list[list[float]]:
        _guard(data_class)
        body = self._post("embed", {"model": self.embed_model, "texts": texts,
                                    "input_type": input_type, "embedding_types": ["float"]})
        return body["embeddings"]["float"]

    def rerank(self, query: str, docs: list[Doc], k: int = 10,
               data_class: DataClass = DataClass.PUBLIC) -> list[str]:
        _guard(data_class)
        body = self._post("rerank", {"model": self.rerank_model, "query": query,
                                     "documents": [d.text for d in docs], "top_n": k})
        return [docs[int(r["index"])].doc_id for r in body["results"]]


class CloudflareRetrieval:
    name = "cloudflare"
    embed_model = "@cf/baai/bge-m3"
    rerank_model = "@cf/baai/bge-reranker-base"

    def __init__(self, transport: Transport = http_transport, timeout: float = 30.0) -> None:
        self.transport, self.timeout, self.calls = transport, timeout, 0

    def _post(self, model: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        account = _key("CLOUDFLARE_ACCOUNT_ID", self.name)
        status, body = self.transport(
            f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}",
            payload, {"Authorization": f"Bearer {_key('CLOUDFLARE_API_KEY', self.name)}"},
            self.timeout)
        if status != 200 or not body.get("success", True):
            raise ProviderError(self.name, status, str(body.get("errors", ""))[:160])
        return body.get("result", {})

    def embed(self, texts: list[str], input_type: str = "search_document",
              data_class: DataClass = DataClass.PUBLIC) -> list[list[float]]:
        _guard(data_class)
        return self._post(self.embed_model, {"text": texts})["data"]

    def rerank(self, query: str, docs: list[Doc], k: int = 10,
               data_class: DataClass = DataClass.PUBLIC) -> list[str]:
        _guard(data_class)
        result = self._post(self.rerank_model,
                            {"query": query, "contexts": [{"text": d.text} for d in docs]})
        rows = result.get("response", result if isinstance(result, list) else [])
        ordered = sorted(rows, key=lambda r: float(r.get("score", 0)), reverse=True)
        return [docs[int(r["id"])].doc_id for r in ordered[:k]]


class NvidiaRetrieval:
    name = "nvidia"
    # nv-embedqa-e5-v5 EOL 2026-08-25 (410 verificato Fase63); override env per smoke.
    embed_model = os.environ.get("NVIDIA_EMBED_MODEL", "nvidia/llama-3.2-nv-embedqa-1b-v2")

    def __init__(self, transport: Transport = http_transport, timeout: float = 30.0) -> None:
        self.transport, self.timeout, self.calls = transport, timeout, 0

    def embed(self, texts: list[str], input_type: str,
              data_class: DataClass = DataClass.PUBLIC) -> list[list[float]]:
        _guard(data_class)
        self.calls += 1
        kind = "query" if input_type == "search_query" else "passage"
        status, body = self.transport(
            "https://integrate.api.nvidia.com/v1/embeddings",
            {"model": self.embed_model, "input": texts, "input_type": kind,
             "encoding_format": "float"},
            {"Authorization": f"Bearer {_key('NVIDIA_API_KEY', self.name)}"}, self.timeout)
        if status != 200:
            raise ProviderError(self.name, status, str(body.get("detail", body.get("message", "")))[:160])
        rows = sorted(body["data"], key=lambda r: int(r["index"]))
        return [r["embedding"] for r in rows]


def bench_embed(name: str, provider: Any, docs: list[Doc], queries: list[Query]) -> BenchResult:
    start = time.perf_counter()
    try:
        doc_vecs = provider.embed([d.text for d in docs], "search_document")
        query_vecs = provider.embed([q.text for q in queries], "search_query")
        rankings = {q.query_id: rank_by_embedding(docs, doc_vecs, qv)
                    for q, qv in zip(queries, query_vecs)}
        r5, r10, mrr = metrics(rankings, queries)
        return BenchResult(name, r5, r10, mrr, (time.perf_counter() - start) * 1000,
                           provider.calls, "ok", f"dim={len(doc_vecs[0]) if doc_vecs else 0}")
    except Exception as exc:  # evidenza, mai segreti
        return BenchResult(name, 0, 0, 0, (time.perf_counter() - start) * 1000,
                           getattr(provider, "calls", 0), "error", str(exc)[:200])


def bench_rerank(name: str, provider: Any, docs: list[Doc], queries: list[Query],
                 candidates: dict[str, list[str]]) -> BenchResult:
    """Rerank sui candidati FTS5 top-10: misura guadagno ordinamento, non recall nuovo."""
    by_id = {d.doc_id: d for d in docs}
    start = time.perf_counter()
    try:
        rankings = {}
        for q in queries:
            cand = [by_id[d] for d in candidates[q.query_id]]
            rankings[q.query_id] = provider.rerank(q.text, cand) if cand else []
        r5, r10, mrr = metrics(rankings, queries)
        return BenchResult(name, r5, r10, mrr, (time.perf_counter() - start) * 1000,
                           provider.calls, "ok", "rerank su candidati FTS5 top10")
    except Exception as exc:
        return BenchResult(name, 0, 0, 0, (time.perf_counter() - start) * 1000,
                           getattr(provider, "calls", 0), "error", str(exc)[:200])

# --- Shadow embed PUBLIC: cache + ledger, nessuna attivazione default ---
import hashlib
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ShadowCall:
    provider: str
    model: str
    data_class: str
    input_type: str
    texts: int
    cache_hits: int
    latency_ms: float
    status: str
    error_kind: str = ""


class EmbedShadow:
    """Wrapper shadow: cache embedding + ledger SQLite fuori repo.

    Chiave cache = sha256(provider|model|data_class|input_type|text):
    mai riuso tra classi dati/modelli diversi. Solo PUBLIC verso trial.
    Ledger registra conteggi/latenza/stato, mai testi o segreti.
    """

    def __init__(self, provider: Any, db_path: Path | None = None) -> None:
        self.provider = provider
        self.model = str(getattr(provider, "embed_model", "unknown"))
        self.db_path = db_path or (Path.home() / ".local/state/fangbridge/embed-shadow.sqlite3")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.db_path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS embed_cache ("
            "key TEXT PRIMARY KEY, provider TEXT, model TEXT, data_class TEXT,"
            " input_type TEXT, vector TEXT, created_at REAL)")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS embed_ledger ("
            "ts REAL, provider TEXT, model TEXT, data_class TEXT, input_type TEXT,"
            " texts INTEGER, cache_hits INTEGER, latency_ms REAL, status TEXT,"
            " error_kind TEXT)")
        self._db.commit()
        with contextlib.suppress(OSError):
            os.chmod(self.db_path, 0o600)  # best-effort, db gia creato
        self.calls: list[ShadowCall] = []

    def _key(self, text: str, input_type: str, data_class: DataClass) -> str:
        raw = "|".join([self.provider.name, self.model, data_class.value, input_type, text])
        return hashlib.sha256(raw.encode()).hexdigest()

    def embed(self, texts: list[str], input_type: str,
              data_class: DataClass = DataClass.PUBLIC) -> list[list[float]]:
        _guard(data_class)
        start = time.perf_counter()
        keys = [self._key(t, input_type, data_class) for t in texts]
        found: dict[str, list[float]] = {}
        for key in keys:
            row = self._db.execute(
                "SELECT vector FROM embed_cache WHERE key=?", (key,)).fetchone()
            if row:
                found[key] = json.loads(row[0])
        missing = [(k, t) for k, t in zip(keys, texts) if k not in found]
        status, error_kind = "ok", ""
        try:
            if missing:
                vecs = self.provider.embed([t for _, t in missing], input_type, data_class)
                for (key, _), vec in zip(missing, vecs):
                    found[key] = vec
                    self._db.execute(
                        "INSERT OR REPLACE INTO embed_cache VALUES (?,?,?,?,?,?,?)",
                        (key, self.provider.name, self.model, data_class.value,
                         input_type, json.dumps(vec), time.time()))
                self._db.commit()
        except ProviderError as exc:
            status = f"error_{exc.status}" if exc.status else "error"
            error_kind = "rate_limited" if exc.status == 429 else "provider"
            self._record(input_type, data_class, len(texts),
                         len(texts) - len(missing), start, status, error_kind)
            raise
        self._record(input_type, data_class, len(texts),
                     len(texts) - len(missing), start, status, error_kind)
        return [found[k] for k in keys]

    def _record(self, input_type: str, data_class: DataClass, texts: int,
                hits: int, start: float, status: str, error_kind: str) -> None:
        latency = (time.perf_counter() - start) * 1000
        call = ShadowCall(self.provider.name, self.model, data_class.value,
                          input_type, texts, hits, latency, status, error_kind)
        self.calls.append(call)
        self._db.execute(
            "INSERT INTO embed_ledger VALUES (?,?,?,?,?,?,?,?,?,?)",
            (time.time(), call.provider, call.model, call.data_class,
             call.input_type, call.texts, call.cache_hits, call.latency_ms,
             call.status, call.error_kind))
        self._db.commit()

    def summary(self) -> dict[str, Any]:
        lat = sorted(c.latency_ms for c in self.calls)
        def pct(p: float) -> float:
            if not lat:
                return 0.0
            return lat[min(len(lat) - 1, int(round(p * (len(lat) - 1))))]
        return {
            "provider": self.provider.name, "model": self.model,
            "calls": len(self.calls),
            "texts": sum(c.texts for c in self.calls),
            "cache_hits": sum(c.cache_hits for c in self.calls),
            "errors_429": sum(1 for c in self.calls if c.error_kind == "rate_limited"),
            "errors": sum(1 for c in self.calls if c.status != "ok"),
            "latency_p50_ms": round(pct(0.50), 1),
            "latency_p95_ms": round(pct(0.95), 1),
            "quota_units_texts_uncached": sum(c.texts - c.cache_hits for c in self.calls),
        }
