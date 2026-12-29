"""Fase242 W1 read-only + Fase255 W2 manifest/arm inerte, SOLO PC.

Control plane di sola osservazione: stdlib only (niente fastapi/uvicorn,
core dependencies=[]), bind 127.0.0.1 HARDCODED senza override,
GET/HEAD piu' POST /api/arm|disarm INERTE W2 (TTL in memoria,
enabled_actions sempre [], Origin esatto + Sec-Fetch-Site
same-origin + CSRF synchronizer + bearer/cookie + rate-limit),
token bearer/cookie esistente, zero scritture di stato/dati (unica
scrittura: token file 600 al primo avvio). Il legacy ``server.py``
resta excluded e NON viene importato: le sue POST (chat/exec/set-key)
sono esattamente cio' che W1 vieta. Nessun daemon/timer/systemd:
avvio manuale opt-in, nessun residente nuovo (one-in-one-out:
textual/telegram non toccati).

Mai renderizzati prompt, output modelli, chiavi, path segreti o dati
INTERNAL grezzi: solo aggregati/conteggi/stati da catalogo e ledger
unico aperto ``mode=ro`` (il costruttore UnifiedLedger scriverebbe,
quindi qui si legge sqlite direttamente in sola lettura).
"""
from __future__ import annotations

import argparse
import html
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast
from urllib.parse import parse_qs, quote, urlparse

from .manifest_arm import ArmState, build_manifest, validate_ttl

HOST = "127.0.0.1"  # hardcoded: nessun override host possibile
DEFAULT_PORT = 8787
ROOT = Path(__file__).resolve().parents[3]
COOKIE = "fang_webui"
CSP = ("default-src 'self'; script-src 'self'; style-src 'unsafe-inline'; "
       "img-src 'self' data:; connect-src 'self'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'none'")


def default_token_path() -> Path:
    state = os.environ.get("XDG_STATE_HOME")
    base = Path(state).expanduser() if state else Path.home() / ".local/state"
    return base / "fangbridge" / "webui-readonly" / "token"


def ensure_token(path: Path) -> str:
    """Legge il token; al primo avvio lo crea (dir 700, file 600)."""
    if path.is_file():
        token = path.read_text(encoding="utf-8").strip()
        if len(token) >= 16:
            return token
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    token = secrets.token_urlsafe(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, (token + "\n").encode())
    finally:
        os.close(fd)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return token


def _pss_kb() -> int | None:
    try:
        for line in Path("/proc/self/smaps_rollup").read_text().splitlines():
            if line.startswith("Pss:"):
                return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    return None


def _version(root: Path) -> str:
    try:
        text = (root / "src/fangbridge/__init__.py").read_text(
            encoding="utf-8")
        m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
        return m.group(1) if m else "unknown"
    except OSError:
        return "unknown"


class _JsonCache:
    """Cache in memoria con mtime: niente build pesante per richiesta."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: dict[str, tuple[float, Any]] = {}

    def load(self, path: Path) -> Any:
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return None
        with self._lock:
            hit = self._items.get(str(path))
            if hit and hit[0] == mtime:
                return hit[1]
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        with self._lock:
            self._items[str(path)] = (mtime, data)
        return data


def _ro_db(path: Path) -> sqlite3.Connection | None:
    if not path.is_file():
        return None
    try:
        db = sqlite3.connect(f"file:{quote(str(path))}?mode=ro",
                             uri=True, timeout=2)
        db.execute("PRAGMA query_only=ON")
        return db
    except sqlite3.Error:
        return None


class ReadonlyApp:
    """Stato W1/W2: aggregati read-only, arm inerte, audit in memoria."""

    def __init__(self, root: Path = ROOT, token: str = "",
                 ledger_path: Path | None = None,
                 executor_ledger_path: Path | None = None,
                 clock: Any = None) -> None:
        self.root = Path(root)
        self.token = token
        state = Path.home() / ".local/state/fangbridge"
        self.ledger_path = ledger_path or state / "unified-ledger.sqlite3"
        self.executor_ledger_path = (
            executor_ledger_path
            or state / "lazy-executor" / "lazy-executor.sqlite3")
        self.started = time.time()
        self.cache = _JsonCache()
        self.arm_state = ArmState(clock=clock) if clock else ArmState()
        self.audit = {"starts": 1, "requests": 0, "auth_denied": 0,
                      "method_denied": 0, "host_denied": 0,
                      "csrf_denied": 0, "rate_limited": 0,
                      "arm_ok": 0, "disarm_ok": 0, "arm_conflict": 0}
        self._audit_lock = threading.Lock()

    def bump(self, key: str) -> None:
        with self._audit_lock:
            self.audit[key] = self.audit.get(key, 0) + 1

    # -- sorgenti read-only -------------------------------------------
    def health(self, port: int) -> dict[str, Any]:
        pss = _pss_kb()
        arm = self.arm_state.status()
        return {
            "schema": "fangbridge.webui-readonly-health/1",
            "version": _version(self.root),
            "mode": "w2-manifest-arm-inert",
            "armed": arm["armed"],
            "disarmed": not arm["armed"],
            "enabled_actions": [],
            "arm_expires_in_s": arm["expires_in_s"],
            "safe_mode": None,
            "safe_mode_note": "nessuno stato safe-mode persistito leggibile; "
                              "arm W2 inerte in memoria, nessuna azione "
                              "abilitata, nessun broker",
            "bind": HOST,
            "port": port,
            "uptime_s": round(time.time() - self.started, 1),
            "pss_kb": pss,
            "pss_mb": round(pss / 1024, 1) if pss else None,
        }

    def capabilities(self, query: str) -> dict[str, Any]:
        catalog = self.cache.load(
            self.root / "config/tool-catalog.json") or {}
        states_doc = self.cache.load(
            self.root / "config/component-state.json") or {}
        states = {c.get("id"): c.get("state")
                  for c in states_doc.get("components", [])}
        terms = [t for t in re.split(r"\W+", query.lower()) if t]
        scored: list[tuple[int, dict[str, Any]]] = []
        for entry in catalog.get("entries", []):
            state = states.get(entry.get("id"), entry.get("state"))
            if state in ("excluded", "blocked"):
                continue  # mai suggeriti di default (nota catalogo)
            hay = " ".join([
                str(entry.get("id", "")), str(entry.get("when", "")),
                str(entry.get("kind", "")),
                " ".join(entry.get("tags", []) or [])]).lower()
            score = sum(1 for t in terms if t in hay)
            if terms and score == 0:
                continue
            if not terms and state != "live":
                continue
            card = {k: entry.get(k) for k in (
                "id", "kind", "when", "command", "cost", "ram_mb",
                "schema_tokens", "doc", "gate")}
            card["state"] = state
            scored.append((score, card))
        scored.sort(key=lambda x: (-x[0], str(x[1].get("id"))))
        return {"schema": "fangbridge.webui-capabilities/1",
                "query": query, "max_results": 3,
                "cards": [c for _, c in scored[:3]]}

    def _ledger_agg(self, sql: str,
                    params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        db = _ro_db(self.ledger_path)
        if db is None:
            return []
        try:
            return db.execute(sql, params).fetchall()
        except sqlite3.Error:
            return []
        finally:
            db.close()

    def budget(self) -> dict[str, Any]:
        if not self.ledger_path.is_file():
            return {"available": False,
                    "note": "ledger unico non presente (sola lettura)"}
        rows = self._ledger_agg(
            "SELECT data_class,count(*),coalesce(sum(total_tokens),0),"
            "coalesce(sum(cache_miss),0),coalesce(sum(output_tokens),0),"
            "max(ts) FROM events WHERE kind='budget' GROUP BY data_class")
        by_kind = dict(self._ledger_agg(
            "SELECT kind,count(*) FROM events GROUP BY kind"))
        return {
            "available": True, "source": "unified-ledger (mode=ro)",
            "events_by_kind": by_kind,
            "budget_by_data_class": [
                {"data_class": r[0], "events": r[1],
                 "total_tokens": r[2], "cache_miss": r[3],
                 "output_tokens": r[4], "last_ts": r[5]} for r in rows],
            "note": "solo aggregati; nessun prompt/output/segreto",
        }

    def outcomes(self) -> dict[str, Any]:
        if not self.ledger_path.is_file():
            return {"available": False,
                    "note": "ledger unico non presente (sola lettura)"}
        rows = self._ledger_agg(
            "SELECT experiment,variant,data_class,count(*),"
            "round(avg(quality),3),coalesce(sum(critical),0) "
            "FROM events WHERE kind='outcome' AND experiment<>'' "
            "GROUP BY experiment,variant,data_class "
            "ORDER BY experiment,variant LIMIT 50")
        totals = self._ledger_agg(
            "SELECT count(*),coalesce(sum(critical),0) FROM events "
            "WHERE kind='outcome'")
        total, critical = totals[0] if totals else (0, 0)
        return {
            "available": True, "source": "unified-ledger (mode=ro)",
            "total_outcomes": total, "critical_total": critical,
            "experiments": [
                {"experiment": r[0], "variant": r[1], "data_class": r[2],
                 "n": r[3], "quality_mean": r[4], "critical": r[5]}
                for r in rows],
            "note": "solo aggregati; nessun task_hash/meta/prompt",
        }

    def executor_admissions(self) -> dict[str, Any]:
        db = _ro_db(self.executor_ledger_path)
        if db is None:
            return {"available": False,
                    "note": "ledger lazy-executor non presente/leggibile"}
        try:
            decisions = dict(db.execute(
                "SELECT decision,count(*) FROM outcomes "
                "GROUP BY decision").fetchall())
            outcomes = dict(db.execute(
                "SELECT outcome,count(*) FROM outcomes "
                "GROUP BY outcome").fetchall())
            reservations = dict(db.execute(
                "SELECT state,count(*) FROM reservations "
                "GROUP BY state").fetchall())
            active = [{"component": r[0], "ram_mb": r[1], "state": r[2]}
                      for r in db.execute(
                          "SELECT component,ram_mb,state FROM reservations "
                          "WHERE state IN ('reserved','committed') "
                          "ORDER BY ts LIMIT 20")]
        except sqlite3.Error:
            return {"available": False,
                    "note": "schema lazy-executor non leggibile"}
        finally:
            db.close()
        return {"available": True,
                "source": "lazy-executor ledger (mode=ro)",
                "decisions": decisions, "outcomes": outcomes,
                "reservations_by_state": reservations,
                "active_reservations": active,
                "note": "sola lettura: nessuna admission/esecuzione da W1"}


def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _cards_html(cards: list[dict[str, Any]]) -> str:
    if not cards:
        return "<p>Nessuna card (max 3, excluded/blocked mai suggeriti).</p>"
    out = []
    for c in cards:
        out.append(
            "<article><h3>{id}</h3><p>{when}</p>"
            "<p>stato: {state} · tipo: {kind} · costo: {cost} · "
            "RAM dichiarata: {ram} MiB</p>"
            "<p><code>{command}</code></p>"
            "<p>doc: {doc} · gate: {gate}</p></article>".format(
                id=_esc(c.get("id")), when=_esc(c.get("when")),
                state=_esc(c.get("state")), kind=_esc(c.get("kind")),
                cost=_esc(c.get("cost")), ram=_esc(c.get("ram_mb")),
                command=_esc(c.get("command")), doc=_esc(c.get("doc")),
                gate=_esc(c.get("gate"))))
    return "\n".join(out)


def _cockpit_html(app: ReadonlyApp, port: int) -> str:
    health = app.health(port)
    budget = app.budget()
    outcomes = app.outcomes()
    executor = app.executor_admissions()
    csrf = _esc(app.arm_state.csrf_token)
    return f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8">
<title>FangBridge WebUI W2 manifest/arm inerte (solo PC)</title>
<meta name="csrf-token" content="{csrf}">
<script src="/static/htmx.min.js"></script>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;max-width:60rem}}
article{{border:1px solid #888;border-radius:.5rem;padding:.5rem 1rem;
margin:.5rem 0}}code{{word-break:break-all}}</style></head>
<body>
<h1>FangBridge — cockpit W2 manifest/arm inerte (solo PC)</h1>
<p>Arm inerte: TTL in memoria, <code>enabled_actions=[]</code> sempre,
nessuna chat/esecuzione/scrittura/broker. Manifest deterministico:
<code>GET /api/manifest</code> (max 3 card senza comandi). Chat resta
<code>codewhale web</code> 127.0.0.1:7878.</p>
<section><h2>Arm inerte (TTL default 60s, max 120s)</h2>
<p>armed: {_esc(health['armed'])} · scade tra {_esc(health['arm_expires_in_s'])}s · enabled_actions: []</p>
<button hx-post="/api/arm" hx-swap="none"
 hx-headers='{{"X-CSRF-Token": "{csrf}"}}'>Arm inerte 60s</button>
<button hx-post="/api/disarm" hx-swap="none"
 hx-headers='{{"X-CSRF-Token": "{csrf}"}}'>Disarm</button></section>
<section><h2>Health</h2>
<p>versione {_esc(health['version'])} · bind {_esc(health['bind'])}:{_esc(port)}
· uptime {_esc(health['uptime_s'])}s · PSS {_esc(health['pss_mb'])} MiB
· armed: {_esc(health['armed'])}</p></section>
<section><h2>Capacita' (max 3 card)</h2>
<form hx-get="/fragment/capabilities" hx-target="#cards" hx-swap="innerHTML">
<label>Cerca <input name="q" type="search" maxlength="200"></label>
<button type="submit">Cerca</button></form>
<div id="cards">{_cards_html(app.capabilities('')['cards'])}</div></section>
<section><h2>Budget (aggregati ledger unico)</h2>
<pre>{_esc(json.dumps(budget, indent=2, ensure_ascii=False))}</pre></section>
<section><h2>Outcome (aggregati)</h2>
<pre>{_esc(json.dumps(outcomes, indent=2, ensure_ascii=False))}</pre></section>
<section><h2>Executor admissions (sola lettura)</h2>
<pre>{_esc(json.dumps(executor, indent=2, ensure_ascii=False))}</pre></section>
<p>Eventi: <code>/events</code> SSE heartbeat aggregato.
Audit minimo: <code>/api/audit</code>.</p>
</body></html>"""


class _Handler(BaseHTTPRequestHandler):
    server_version = "FangWebUIReadonly/1"
    protocol_version = "HTTP/1.1"

    # niente log: la query di bootstrap contiene il token
    def log_message(self, *args: Any) -> None:
        pass

    @property
    def app(self) -> ReadonlyApp:
        return self.server.app  # type: ignore[attr-defined]

    @property
    def port(self) -> int:
        return int(cast(tuple[Any, ...],
                        self.server.server_address)[1])

    def _send(self, code: int, body: bytes, ctype: str,
              extra: dict[str, str] | None = None,
              head: bool = False) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if not head and body:
            self.wfile.write(body)

    def _json(self, code: int, obj: Any, head: bool = False,
              extra: dict[str, str] | None = None) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(),
                   "application/json; charset=utf-8", extra, head)

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        return host in (f"127.0.0.1:{self.port}",
                        f"localhost:{self.port}")

    def _origin_ok(self) -> bool:
        for name in ("Origin", "Referer"):
            value = self.headers.get(name)
            if not value:
                continue
            parsed = urlparse(value)
            if parsed.scheme != "http" or parsed.hostname not in (
                    "127.0.0.1", "localhost") or parsed.port != self.port:
                return False
        return True

    def _token_ok(self, presented: str | None) -> bool:
        if not presented:
            return False
        return hmac.compare_digest(presented, self.app.token)

    def _authed(self) -> bool:
        auth = self.headers.get("Authorization") or ""
        if auth.startswith("Bearer ") and self._token_ok(auth[7:].strip()):
            return True
        for part in (self.headers.get("Cookie") or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == COOKIE and self._token_ok(value):
                return True
        return False

    def _deny_method(self) -> None:
        self.app.bump("method_denied")
        path = urlparse(self.path).path
        allow = "POST" if path in ("/api/arm", "/api/disarm") \
            else "GET, HEAD"
        self._json(405, {"error": "metodo non ammesso su questa rotta W2"},
                   extra={"Allow": allow})

    do_PUT = _deny_method
    do_DELETE = _deny_method
    do_PATCH = _deny_method
    do_OPTIONS = _deny_method

    def _arm_body_ttl(self) -> tuple[Any, bool]:
        """Body POST arm/disarm: vuoto o {"ttl_s": int}, max 1024 byte."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > 1024:
            self._json(400, {"error": "body arm troppo grande/non valido"})
            return None, False
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return None, True
        ctype = (self.headers.get("Content-Type") or "").split(";")[0]
        if ctype.strip().lower() != "application/json":
            self._json(400, {"error": "Content-Type application/json"})
            return None, False
        try:
            body = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"error": "JSON non valido"})
            return None, False
        if not isinstance(body, dict) or set(body) - {"ttl_s"}:
            self._json(400, {"error": "solo campo ttl_s ammesso"})
            return None, False
        return body.get("ttl_s"), True

    def do_POST(self) -> None:
        """W2: solo POST /api/arm|disarm inerte; altrove 405.

        Difese in ordine: Host loopback, rate-limit, Origin ESATTO
        (http://<host-header>, niente path/slash), Sec-Fetch-Site
        same-origin obbligatorio, bearer/cookie token esistente
        (Authorization presente deve essere bearer valido), CSRF
        synchronizer X-CSRF-Token. Zero scritture, nessun broker.
        """
        self.app.bump("requests")
        path = urlparse(self.path).path
        if path not in ("/api/arm", "/api/disarm"):
            self._deny_method()
            return
        if not self._host_ok():
            self.app.bump("host_denied")
            self._json(403, {"error": "host non loopback"})
            return
        ok, retry = self.app.arm_state.rate_ok()
        if not ok:
            self.app.bump("rate_limited")
            self._json(429, {"error": "rate-limit arm/disarm"},
                       extra={"Retry-After": str(retry)})
            return
        host = (self.headers.get("Host") or "").strip().lower()
        if (self.headers.get("Origin") or "") != f"http://{host}":
            self.app.bump("host_denied")
            self._json(403, {"error": "Origin esatto richiesto"})
            return
        if (self.headers.get("Sec-Fetch-Site") or "") != "same-origin":
            self.app.bump("host_denied")
            self._json(403, {"error": "Sec-Fetch-Site same-origin richiesto"})
            return
        auth = self.headers.get("Authorization")
        authed = (auth.startswith("Bearer ")
                  and self._token_ok(auth[7:].strip())
                  if auth is not None else self._authed())
        if not authed:
            self.app.bump("auth_denied")
            self._json(401, {"error": "token richiesto"})
            return
        if not self.app.arm_state.csrf_ok(
                self.headers.get("X-CSRF-Token")):
            self.app.bump("csrf_denied")
            self._json(403, {"error": "CSRF token richiesto/non valido"})
            return
        ttl, body_ok = self._arm_body_ttl()
        if not body_ok:
            return
        if path == "/api/disarm":
            if ttl is not None:
                self._json(400, {"error": "disarm senza ttl_s"})
                return
            self.app.bump("disarm_ok")
            self._json(200, {"schema": "fangbridge.webui-arm/1",
                             **self.app.arm_state.disarm()})
            return
        try:
            ttl_s = validate_ttl(ttl)
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
            return
        armed_now, status = self.app.arm_state.arm(ttl_s)
        if not armed_now:
            self.app.bump("arm_conflict")
            self._json(409, {"error": "gia armato (inerte)",
                             "schema": "fangbridge.webui-arm/1", **status})
            return
        self.app.bump("arm_ok")
        self._json(200, {"schema": "fangbridge.webui-arm/1", **status})

    def do_HEAD(self) -> None:
        self._handle(head=True)

    def do_GET(self) -> None:
        self._handle(head=False)

    def _handle(self, head: bool) -> None:
        self.app.bump("requests")
        if not self._host_ok() or not self._origin_ok():
            self.app.bump("host_denied")
            self._json(403, {"error": "host/origin non loopback"}, head)
            return
        parsed = urlparse(self.path)
        path, qs = parsed.path, parse_qs(parsed.query)
        # Bootstrap browser: token in query SOLO su /, poi cookie Strict
        # HttpOnly e redirect pulito senza token in URL.
        if path == "/" and not self._authed():
            presented = (qs.get("token") or [""])[0]
            if self._token_ok(presented):
                self._send(302, b"", "text/plain", {
                    "Location": "/",
                    "Set-Cookie": f"{COOKIE}={self.app.token}; HttpOnly; "
                                  "SameSite=Strict; Path=/"},
                    head)
                return
        if not self._authed():
            self.app.bump("auth_denied")
            if path.startswith("/api/") or path == "/events":
                self._json(401, {"error": "token richiesto"}, head)
            else:
                self._send(401, (
                    "<!DOCTYPE html><html lang=\"it\"><body>"
                    "<h1>401 — token richiesto</h1><p>Apri l'URL stampato "
                    "nel terminale da scripts/fang-webui-readonly "
                    "(solo su questo PC).</p></body></html>").encode(),
                    "text/html; charset=utf-8", head=head)
            return
        if path == "/":
            self._send(200, _cockpit_html(self.app, self.port).encode(),
                       "text/html; charset=utf-8", head=head)
        elif path == "/static/htmx.min.js":
            asset = (self.app.root
                     / "src/fangbridge/webui/static/htmx.min.js")
            try:
                body = asset.read_bytes()
            except OSError:
                self._json(404, {"error": "asset assente"}, head)
                return
            self._send(200, body, "text/javascript; charset=utf-8",
                       head=head)
        elif path == "/fragment/capabilities":
            q = (qs.get("q") or [""])[0][:200]
            fragment = (f"<p>Query: {_esc(q)}</p>"
                        + _cards_html(self.app.capabilities(q)["cards"]))
            self._send(200, fragment.encode(), "text/html; charset=utf-8",
                       head=head)
        elif path == "/api/health":
            self._json(200, self.app.health(self.port), head)
        elif path == "/api/capabilities":
            q = (qs.get("q") or [""])[0][:200]
            self._json(200, self.app.capabilities(q), head)
        elif path == "/api/budget":
            self._json(200, self.app.budget(), head)
        elif path == "/api/outcomes":
            self._json(200, self.app.outcomes(), head)
        elif path == "/api/executor/admissions":
            self._json(200, self.app.executor_admissions(), head)
        elif path == "/api/manifest":
            q = (qs.get("q") or [""])[0][:200]
            self._send(200, build_manifest(self.app.root, q),
                       "application/json; charset=utf-8", head=head)
        elif path == "/api/csrf":
            self._json(200, {"schema": "fangbridge.webui-csrf/1",
                             "header": "X-CSRF-Token",
                             "csrf_token": self.app.arm_state.csrf_token},
                       head)
        elif path in ("/api/arm", "/api/disarm"):
            self.app.bump("method_denied")
            self._json(405, {"error": "arm/disarm solo POST"},
                       head, extra={"Allow": "POST"})
        elif path == "/api/audit":
            self._json(200, {"schema": "fangbridge.webui-audit/1",
                             "in_memory_only": True,
                             **self.app.audit}, head)
        elif path == "/events":
            self._events(head, once=(qs.get("once") or [""])[0] == "1")
        else:
            self._json(404, {"error": "rotta assente in W2"}, head)

    def _events(self, head: bool, once: bool = False) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        if head:
            return
        try:
            while True:
                payload = {"health": self.app.health(self.port),
                           "events_by_kind":
                               self.app.budget().get("events_by_kind", {}),
                           "audit": dict(self.app.audit)}
                self.wfile.write(
                    f"event: heartbeat\ndata: "
                    f"{json.dumps(payload, ensure_ascii=False)}\n\n"
                    .encode())
                self.wfile.flush()
                if once:
                    return
                time.sleep(15)
        except (BrokenPipeError, ConnectionResetError, OSError):
            return


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(port: int = DEFAULT_PORT, root: Path = ROOT,
                clock: Any = None,
                token: str = "",
                ledger_path: Path | None = None,
                executor_ledger_path: Path | None = None) -> _Server:
    """Server W2: bind SEMPRE 127.0.0.1 (porta 0 = effimera, test)."""
    server = _Server((HOST, int(port)), _Handler)
    server.app = ReadonlyApp(root=root, token=token,  # type: ignore[attr-defined]
                             ledger_path=ledger_path,
                             executor_ledger_path=executor_ledger_path,
                             clock=clock)
    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="FangBridge WebUI W2 manifest/arm inerte, solo PC "
                    "(bind 127.0.0.1 hardcoded, arm inerte TTL<=120s)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="porta loopback (default 8787); host fisso")
    args = parser.parse_args(argv)
    if not (1024 <= args.port <= 65535):
        parser.error("--port deve essere 1024-65535")
    token = ensure_token(default_token_path())
    server = make_server(port=args.port, token=token)
    print(f"FangBridge WebUI W2 manifest/arm inerte (solo PC)\n"
          f"Apri nel browser di questo PC:\n"
          f"  http://{HOST}:{args.port}/?token={token}\n"
          f"Ctrl+C per spegnere. Nessun daemon, arm inerte, zero scritture.",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
