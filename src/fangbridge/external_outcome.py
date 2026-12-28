"""Fase246 — outcome appaiati Crawl4AI/Stirling + probe Runtime API.

Rubric pre-registrata, deterministica, zero token modello:
- Crawl (PUBLIC): control Firecrawl hosted keyless, treatment Crawl4AI
  locale. Qualita': success 0.5 + keyword attesa nel testo/head 0.3 +
  markdown>=500 char 0.2. Latenza/PSS riportati, mai nascosti.
- Stirling (INTERNAL sintetico locale): control pdftotext, treatment
  Stirling on-demand. Qualita': testo atteso contenuto (1.0/0.0).
- Runtime probe: avvia app-server http loopback porta effimera dedicata,
  token generato in env (mai argv/log), solo GET /health e /v1/usage
  (schema chiavi, valori aggregati non riportati), spegnimento sempre.
  Nessuna sessione/turno/approvazione: drive resta gate separato operator.
Promozione: nessuna automatica; gate >=10 coppie, beneficio>=10%,
qualita'/latenza/turni senza regressioni, zero critici, ok operator.
"""
from __future__ import annotations
import hashlib, json, os, secrets, signal, statistics, subprocess, time
import urllib.error, urllib.request
from pathlib import Path
from typing import Any
from fangbridge.external_tools_shadow import (crawl4ai_fetch,
    stirling_pdf_text, synthetic_pdf, validate_public_url)

ROOT = Path(__file__).resolve().parents[2]
CRAWL_DATASET = [
 ("https://example.com/", "Example Domain"),
 ("https://en.wikipedia.org/wiki/Kaprekar%27s_routine", "6174"),
 ("https://developer.mozilla.org/en-US/docs/Web/JavaScript", "JavaScript"),
 ("https://www.python.org/", "Python"),
 ("https://news.ycombinator.com/", "Hacker News"),
 ("https://docs.python.org/3/library/asyncio.html", "asyncio"),
 ("https://en.wikipedia.org/wiki/Golden_ratio", "golden ratio"),
 ("https://www.rfc-editor.org/rfc/rfc9110.html", "HTTP Semantics"),
 ("https://arxiv.org/abs/1706.03762", "Attention Is All You Need"),
 ("https://www.w3.org/TR/html52/", "HTML"),
]
STIRLING_TEXTS = [f"FangBridge outcome PDF numero {i} Kaprekar 6174"
                  for i in range(1, 6)]
RUNTIME_GET_ALLOWLIST = ("/health", "/v1/usage")

def score_crawl(success: bool, chars: int, text: str, keyword: str) -> float:
    return round((0.5 if success else 0.0)
                 + (0.3 if keyword.lower() in (text or "").lower() else 0.0)
                 + (0.2 if chars >= 500 else 0.0), 3)

def _firecrawl(url: str) -> dict[str, Any]:
    validate_public_url(url)
    t0 = time.monotonic()
    r = subprocess.run([str(ROOT / "scripts/fang-firecrawl-public"),
                        "scrape", url], capture_output=True, text=True,
                       timeout=120, cwd=ROOT)
    latency = round((time.monotonic() - t0) * 1000)
    text, success = "", False
    try:
        outer = json.loads(r.stdout)
        inner = json.loads(outer.get("content") or "{}")
        text = str(inner.get("markdown") or "")
        success = r.returncode == 0 and bool(text)
    except Exception:
        pass
    return {"success": success, "chars": len(text), "text": text,
            "latency_ms": latency, "pss_peak_mb": 0.0,
            "exit_code": r.returncode}

def run_crawl_pairs(limit: int = 10) -> list[dict[str, Any]]:
    pairs = []
    for i, (url, kw) in enumerate(CRAWL_DATASET[:limit], 1):
        c = _firecrawl(url)
        t = crawl4ai_fetch(url, "public", timeout=150)
        res = t.get("result") or {}
        t_text = str(res.get("markdown_head") or "")
        t_chars = int(res.get("markdown_chars") or 0)
        t_ok = bool(res.get("success"))
        pairs.append({
            "pair": i, "host": url.split("/")[2], "keyword": kw,
            "control": {"tool": "firecrawl-public", "success": c["success"],
                "chars": c["chars"], "latency_ms": c["latency_ms"],
                "pss_peak_mb": 0.0,
                "quality": score_crawl(c["success"], c["chars"],
                                       c["text"], kw)},
            "treatment": {"tool": "crawl4ai-shadow", "success": t_ok,
                "chars": t_chars, "latency_ms": t.get("latency_ms"),
                "pss_peak_mb": t.get("pss_peak_mb"),
                "quality": score_crawl(t_ok, t_chars, t_text, kw)}})
    return pairs

def run_stirling_pairs(tmp: Path) -> list[dict[str, Any]]:
    pairs = []
    for i, text in enumerate(STIRLING_TEXTS, 1):
        pdf = tmp / f"outcome-{i}.pdf"
        pdf.write_bytes(synthetic_pdf(text))
        t0 = time.monotonic()
        r = subprocess.run(["pdftotext", str(pdf), "-"],
                           capture_output=True, text=True, timeout=60)
        c_lat = round((time.monotonic() - t0) * 1000)
        c_ok = text in (r.stdout or "")
        t = stirling_pdf_text(str(pdf), "internal", timeout=240)
        t_ok = text in str(t.get("text_head") or "")
        pairs.append({"pair": i,
            "control": {"tool": "pdftotext", "success": c_ok,
                "chars": len(r.stdout or ""), "latency_ms": c_lat,
                "pss_peak_mb": 0.0, "quality": 1.0 if c_ok else 0.0},
            "treatment": {"tool": "stirling-pdf-shadow", "success": t_ok,
                "chars": t.get("text_chars"),
                "latency_ms": (t.get("boot_ms") or 0)
                              + (t.get("job_ms") or 0),
                "boot_ms": t.get("boot_ms"), "job_ms": t.get("job_ms"),
                "pss_peak_mb": t.get("pss_peak_mb"),
                "quality": 1.0 if t_ok else 0.0}})
    return pairs

def summarize(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    def med(variant: str, key: str) -> float:
        vals = [float(p[variant][key]) for p in pairs
                if p[variant].get(key) is not None]
        return round(statistics.median(vals), 3) if vals else 0.0
    return {"pairs": len(pairs),
        "quality_control": med("control", "quality"),
        "quality_treatment": med("treatment", "quality"),
        "latency_ms_control": med("control", "latency_ms"),
        "latency_ms_treatment": med("treatment", "latency_ms"),
        "pss_mb_treatment": med("treatment", "pss_peak_mb"),
        "success_control": sum(p["control"]["success"] for p in pairs),
        "success_treatment": sum(p["treatment"]["success"] for p in pairs),
        "critical": 0, "promoted": False}

def record_pairs(experiment: str, pairs: list[dict[str, Any]],
                 data_class: str) -> int:
    from fangbridge.unified_ledger import UnifiedLedger
    led = UnifiedLedger()
    n = 0
    try:
        for p in pairs:
            for variant in ("control", "treatment"):
                v = p[variant]
                n += led.record(kind="outcome", source="fase246",
                    source_id=f"{experiment}-{p['pair']}-{variant}",
                    experiment=experiment, variant=variant,
                    route=v["tool"], data_class=data_class,
                    latency_ms=float(v.get("latency_ms") or 0),
                    quality=float(v["quality"]), critical=False,
                    outcome="ok" if v["success"] else "fail",
                    task_hash=hashlib.sha256(
                        f"{experiment}-{p['pair']}".encode()
                    ).hexdigest()[:16],
                    meta={"chars": v.get("chars"),
                          "pss_peak_mb": v.get("pss_peak_mb")})
    finally:
        led.close()
    return n

def runtime_probe(port: int = 17878) -> dict[str, Any]:
    """Solo GET allowlist; token env effimero mai riportato."""
    exe = Path("~/.local/bin/codewhale").expanduser()
    if not exe.exists():
        return {"status": "blocked", "detail": "codewhale assente"}
    tok = secrets.token_hex(16)
    env = dict(os.environ, CODEWHALE_RUNTIME_TOKEN=tok)
    proc = subprocess.Popen([str(exe), "app-server", "--http",
        "--host", "127.0.0.1", "--port", str(port),
        "--permission-mode", "plan"], env=env, cwd="/tmp",
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True)
    out: dict[str, Any] = {"status": "probe", "bind": "127.0.0.1",
                           "port": port, "endpoints": {}}
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and proc.poll() is None:
            try:
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/health",
                        timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        for path in RUNTIME_GET_ALLOWLIST:
            for auth in (False, True):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}{path}",
                    headers={"Authorization": f"Bearer {tok}"}
                    if auth else {})
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        body, code = r.read(65536), r.status
                except urllib.error.HTTPError as e:
                    body, code = e.read(65536), e.code
                keys: list[str] = []
                try:
                    parsed = json.loads(body)
                    if isinstance(parsed, dict):
                        keys = sorted(parsed.keys())
                except Exception:
                    pass
                out["endpoints"][f"{path} {'auth' if auth else 'noauth'}"] = {
                    "http": code, "json_keys": keys}
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except Exception:
                os.killpg(proc.pid, signal.SIGKILL)
    out["stopped"] = proc.poll() is not None
    out["drive"] = "blocked_gate_operator_separato"
    return out

def main(argv: list[str] | None = None) -> int:
    import argparse, tempfile
    ap = argparse.ArgumentParser(description="Fase246 outcome/runtime")
    ap.add_argument("action", choices=["crawl", "stirling", "runtime",
                                       "dataset"])
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--limit", type=int, default=10)
    ns = ap.parse_args(argv)
    if ns.action == "dataset":
        result: Any = {"crawl": CRAWL_DATASET,
                       "stirling_texts": len(STIRLING_TEXTS),
                       "runtime_allowlist": RUNTIME_GET_ALLOWLIST}
    elif ns.action == "runtime":
        result = runtime_probe()
    elif ns.action == "crawl":
        pairs = run_crawl_pairs(ns.limit)
        result = {"experiment": "fase246-crawl4ai-vs-firecrawl",
                  "summary": summarize(pairs), "pairs": pairs}
        if ns.record:
            result["ledger_inserted"] = record_pairs(
                result["experiment"], pairs, "public")
    else:
        with tempfile.TemporaryDirectory() as td:
            pairs = run_stirling_pairs(Path(td))
        result = {"experiment": "fase246-stirling-vs-pdftotext",
                  "summary": summarize(pairs), "pairs": pairs}
        if ns.record:
            result["ledger_inserted"] = record_pairs(
                result["experiment"], pairs, "internal")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
