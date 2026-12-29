"""Fase245 — Browser Use / Crawl4AI / Stirling PDF opt-in shadow gated.

Tre capacita' occasionali, nessuna residente/default/live:
- Browser Use 1.0.12 (MIT): agente browser semantico. Il modello scrive
  Python eseguito localmente (REPL/CDP): Fase261 sandbox bwrap +
  egress proxy dimostrata con negativi su local-host (doc261), ma ``run``
  resta BLOCCATO senza gate operator completo (allowlist domini +
  upstream LLM/modello/cap): il runner non configura alcun LLM.
  Ammessi status/probe/plan/smoke PUBLIC senza LLM in sandbox.
  Mai cloud browser/CAPTCHA/proxy a pagamento, mai login/cookie operator.
- Crawl4AI 0.9.7 (Apache-2.0 + attribuzione): libreria one-shot,
  una pagina PUBLIC alla volta, Chrome di sistema, nessuna chiave LLM,
  nessun server Docker/MCP, niente stealth/proxy.
- Stirling PDF v3.6.3 server.jar (open-core, core MIT): on-demand
  loopback con JRE isolata, file locali INTERNAL/PUBLIC, spegnimento a
  fine job, nessun daemon. OCR richiede tool esterni assenti: dichiarato.

Guard comuni: data-class (web/free solo PUBLIC pubblicabile, SECRET mai),
URL pubblica https senza credenziali/IP privati (loopback solo sintetico
esplicito), timeout/output cap, PSS misurato da /proc smaps_rollup,
outcome tecnico senza contenuti sensibili. Promozione solo per cella:
>=10 coppie, beneficio >=10%, qualita'/latenza/turni senza regressioni,
zero critici, gate operator. Fallback: Playwright/Firecrawl/MarkItDown.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from fangbridge.web_sanitize import audit_record, sanitize_web_content

P1 = Path("~/.local/share/fangbridge/p1").expanduser()
TOOLS: dict[str, dict[str, Any]] = {
    "browser-use-shadow": {
        "version": "1.0.12", "license": "MIT",
        "venv": P1 / "browser-use-1.0.12" / "venv",
        "data_classes": ["public"], "ram_mb": 700,
        "fallback": "playwright-public",
        "gate": "sandbox bwrap+egress dimostrata (Fase261); run "
                "bloccato senza allowlist domini + LLM upstream/"
                "modello/cap operator; mai cloud/login/cookie/CAPTCHA",
    },
    "crawl4ai-shadow": {
        "version": "0.9.7", "license": "Apache-2.0 + attribuzione",
        "venv": P1 / "crawl4ai-0.9.7" / "venv",
        "data_classes": ["public"], "ram_mb": 700,
        "fallback": "firecrawl-public/playwright-public/markitdown-local",
        "gate": "una pagina PUBLIC, Chrome sistema, no LLM key/server/"
                "stealth/proxy/deep-crawl",
    },
    "stirling-pdf-shadow": {
        "version": "v3.6.3", "license": "open-core (core MIT)",
        "jar": P1 / "stirling-pdf-3.6.3" / "Stirling-PDF-server.jar",
        "java": P1 / "stirling-pdf-3.6.3" / "jre" / "bin" / "java",
        "data_classes": ["public", "internal"], "ram_mb": 1200,
        "fallback": "markitdown-local/pdftotext/ghostscript",
        "gate": "on-demand loopback, job singolo, spegnimento; OCR "
                "richiede tesseract/ocrmypdf assenti; SECRET mai",
    },
}
OUTPUT_CAP = 65536
DISPLAY_CAP = 8000


class GuardError(ValueError):
    pass


def validate_public_url(url: str, *, allow_local: bool = False) -> str:
    """Solo https pubblica; loopback http solo sintetico esplicito."""
    p = urllib.parse.urlparse(str(url or "").strip())
    if p.username or p.password:
        raise GuardError("URL con credenziali vietata")
    host = (p.hostname or "").lower()
    if not host:
        raise GuardError("URL senza host")
    if allow_local and host in ("127.0.0.1", "localhost", "::1"):
        if p.scheme not in ("http", "https"):
            raise GuardError("loopback solo http/https")
        return url
    if p.scheme != "https":
        raise GuardError("solo https pubblica (loopback: --allow-local)")
    if host in ("localhost",) or host.endswith((".local", ".internal")):
        raise GuardError("host locale/interno vietato")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and not ip.is_global:
        raise GuardError("IP non globale vietato (SSRF)")
    if p.port not in (None, 443):
        raise GuardError("porta non standard vietata")
    return url


def guard_data_class(tool: str, data_class: str) -> None:
    if tool not in TOOLS:
        raise GuardError(f"tool ignoto {tool}")
    dc = str(data_class or "").lower()
    if dc == "secret":
        raise GuardError("SECRET mai web/free/modello/tool esterno")
    if dc not in TOOLS[tool]["data_classes"]:
        raise GuardError(
            f"{tool}: data-class {dc} non ammessa "
            f"(ammesse {TOOLS[tool]['data_classes']})")


def _exists(tool: str) -> bool:
    cfg = TOOLS[tool]
    if "venv" in cfg:
        return (cfg["venv"] / "bin" / "python").exists()
    return bool(cfg["jar"].exists() and cfg["java"].exists())


def status() -> dict[str, Any]:
    out: dict[str, Any] = {"state": "shadow", "resident": False,
                           "tools": {}}
    for tool, cfg in TOOLS.items():
        out["tools"][tool] = {
            "version": cfg["version"], "license": cfg["license"],
            "installed": _exists(tool), "ram_mb_budget": cfg["ram_mb"],
            "data_classes": cfg["data_classes"],
            "fallback": cfg["fallback"], "gate": cfg["gate"],
        }
    # Fase261: sandbox state is part of the shadow status; reading it
    # executes nothing (no preflight scope probe, no browser).
    from fangbridge.browseruse_sandbox import sandbox_status
    out["tools"]["browser-use-shadow"]["sandbox"] = sandbox_status()
    return out


def plan(tool: str, data_class: str = "public") -> dict[str, Any]:
    guard_data_class(tool, data_class)
    cfg = TOOLS[tool]
    return {"tool": tool, "state": "shadow", "installed": _exists(tool),
            "version": cfg["version"], "data_class": data_class,
            "ram_mb_budget": cfg["ram_mb"], "fallback": cfg["fallback"],
            "gate": cfg["gate"],
            "promotion": ">=10 coppie, beneficio>=10%, zero critici, "
                         "gate operator; mai live/default automatico"}


def _pss_kb(pid: int) -> int:
    try:
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text(
                errors="ignore").splitlines():
            if line.startswith("Pss:"):
                return int(line.split()[1])
    except Exception:
        pass
    return 0


def pss_tree_mb(root_pid: int) -> float:
    """PSS (MiB) del processo e discendenti, da /proc.

    Root first: scanning all of /proc before reading the root races
    short-lived children, whose smaps entry is gone by then and the
    peak reads as 0.
    """
    total = _pss_kb(root_pid)
    ppid: dict[int, int] = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text(errors="ignore")
            ppid[int(entry.name)] = int(stat.rsplit(")", 1)[1].split()[1])
        except Exception:
            continue
    frontier, seen = [root_pid], {root_pid}
    while frontier:
        pid = frontier.pop()
        for child, parent in ppid.items():
            if parent == pid and child not in seen:
                seen.add(child)
                total += _pss_kb(child)
                frontier.append(child)
    return round(total / 1024, 1)


def run_bounded(argv: list[str], *, timeout: int = 120,
                env_extra: dict[str, str] | None = None,
                cwd: str | None = None) -> dict[str, Any]:
    """Esegue argv senza shell, campiona PSS picco, cap output/timeout."""
    env = {k: v for k, v in os.environ.items()
           if not any(s in k.upper() for s in
                      ("KEY", "TOKEN", "SECRET", "PASSWORD"))}
    env.update({"DO_NOT_TRACK": "1", "ANONYMIZED_TELEMETRY": "false",
                "CRAWL4AI_TELEMETRY": "0"})
    if env_extra:
        env.update(env_extra)
    start = time.monotonic()
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, env=env,
                            cwd=cwd, start_new_session=True)
    peak = 0.0
    try:
        # Pre-sample PSS while the child is alive: communicate()
        # first races short processes, whose /proc entry is gone by
        # the time it returns (peak read as 0). Brief window only,
        # then communicate() drains the pipes as before.
        for _ in range(20):
            if proc.poll() is not None:
                break
            # Root PSS direct read is instant; the tree scan can
            # outlive a short child under load.
            peak = max(peak, _pss_kb(proc.pid) / 1024)
            if peak > 0:
                break
            time.sleep(0.005)
        while True:
            peak = max(peak, _pss_kb(proc.pid) / 1024,
                       pss_tree_mb(proc.pid))
            try:
                stdout, stderr = proc.communicate(timeout=0.05)
                break
            except subprocess.TimeoutExpired:
                if time.monotonic() - start > timeout:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        stdout, stderr = proc.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        stdout, stderr = proc.communicate()
                    return {"exit_code": 124, "timeout": True,
                            "latency_ms": round(
                                (time.monotonic() - start) * 1000),
                            "pss_peak_mb": peak,
                            "stdout": (stdout or "")[:OUTPUT_CAP],
                            "stderr_tail": (stderr or "")[-2000:]}
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            pass
        raise
    peak = max(peak, pss_tree_mb(proc.pid))
    return {"exit_code": proc.returncode, "timeout": False,
            "latency_ms": round((time.monotonic() - start) * 1000),
            "pss_peak_mb": peak,
            "stdout": (stdout or "")[:OUTPUT_CAP],
            "stderr_tail": (stderr or "")[-2000:]}


def _summary(result: dict[str, Any]) -> dict[str, Any]:
    out = result.get("stdout", "")
    return {"exit_code": result["exit_code"],
            "timeout": result["timeout"],
            "latency_ms": result["latency_ms"],
            "pss_peak_mb": result["pss_peak_mb"],
            "stdout_chars": len(out),
            "stdout_sha256": hashlib.sha256(out.encode()).hexdigest()[:16],
            "stderr_tail": result.get("stderr_tail", "")[-500:]}


def probe_browser_use() -> dict[str, Any]:
    """Solo import/versione: nessun modello, browser o rete."""
    cfg = TOOLS["browser-use-shadow"]
    if not _exists("browser-use-shadow"):
        return {"tool": "browser-use-shadow", "status": "blocked",
                "detail": "venv isolato non installato"}
    code = ("import importlib.metadata as m, json;"
            "import browser_use;"
            "print(json.dumps({'version': m.version('browser-use'),"
            "'agent': hasattr(browser_use, 'Agent')}))")
    r = run_bounded([str(cfg["venv"] / "bin" / "python"), "-c", code],
                    timeout=60)
    return {"tool": "browser-use-shadow", "status": "probe",
            "run": "blocked_gate_incomplete", **_summary(r),
            "stdout": r["stdout"][:DISPLAY_CAP]}


def run_browser_use(task: str, data_class: str = "public",
                    operator_ok: bool = False,
                    allowed_domains: tuple[str, ...] = ()
                    ) -> dict[str, Any]:
    """Agent run via the Fase261 sandbox, gate-blocked by default.

    The shadow runner configures no LLM upstream, model or caps, so
    this always returns blocked (missing gate pieces listed) and
    executes nothing, even with a domain allowlist and operator_ok.
    Configuring an upstream is a separate operator decision; the key
    would stay host-side in the egress proxy, never in the sandbox.
    """
    guard_data_class("browser-use-shadow", data_class)
    from fangbridge.browseruse_sandbox import run_browseruse_agent
    result = run_browseruse_agent(
        task, allowed_domains=tuple(allowed_domains), llm=None)
    result["operator_ok"] = bool(operator_ok)
    result["fallback"] = "playwright-public"
    return result


def smoke_browser_use(url: str,
                      allowed_domains: tuple[str, ...] = (),
                      data_class: str = "public",
                      timeout: int = 180) -> dict[str, Any]:
    """PUBLIC sandbox smoke without LLM/keys (proxy+Chrome+Browser)."""
    guard_data_class("browser-use-shadow", data_class)
    if not allowed_domains:
        return {"tool": "browser-use-shadow", "status": "blocked",
                "detail": "gate incompleto: allowed_domains; "
                          "smoke non eseguito",
                "data_class": "public"}
    from fangbridge.browseruse_sandbox import run_browseruse_smoke
    return run_browseruse_smoke(url, tuple(allowed_domains),
                                timeout_s=timeout)


_CRAWL_CODE = r"""
import asyncio, json, sys
url = sys.argv[1]
async def main():
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
    bc = BrowserConfig(headless=True, browser_type="chromium",
                       chrome_channel="chrome", verbose=False)
    rc = CrawlerRunConfig(cache_mode=CacheMode.BYPASS, page_timeout=45000,
                          wait_until="domcontentloaded")
    async with AsyncWebCrawler(config=bc) as c:
        r = await c.arun(url=url, config=rc)
    md = ""
    try:
        md = str(r.markdown.fit_markdown or r.markdown.raw_markdown or "")
    except Exception:
        md = str(getattr(r, "markdown", "") or "")
    print(json.dumps({"success": bool(r.success),
                      "status_code": getattr(r, "status_code", None),
                      "markdown_chars": len(md),
                      "markdown_head": md[:2000]}))
asyncio.run(main())
"""


def crawl4ai_fetch(url: str, data_class: str = "public",
                   allow_local: bool = False,
                   timeout: int = 120) -> dict[str, Any]:
    guard_data_class("crawl4ai-shadow", data_class)
    validate_public_url(url, allow_local=allow_local)
    cfg = TOOLS["crawl4ai-shadow"]
    if not _exists("crawl4ai-shadow"):
        return {"tool": "crawl4ai-shadow", "status": "blocked",
                "detail": "venv isolato non installato"}
    r = run_bounded([str(cfg["venv"] / "bin" / "python"), "-c",
                     _CRAWL_CODE, url], timeout=timeout)
    parsed: dict[str, Any] = {}
    for line in reversed(r["stdout"].splitlines()):
        try:
            parsed = json.loads(line)
            break
        except Exception:
            continue
    # Fase247: contenuto web mai grezzo all'agente (pattern FireClaw).
    san = sanitize_web_content(str(parsed.get("markdown_head", "")),
                               source_url=url)
    parsed = {k: v for k, v in parsed.items() if k != "markdown_head"}
    parsed["agent_text"] = san["agent_text"][:DISPLAY_CAP]
    parsed["sanitize"] = audit_record(san)
    return {"tool": "crawl4ai-shadow", "status": "shadow_fetch",
            "url_host": urllib.parse.urlparse(url).hostname,
            **_summary(r), "result": parsed}


def synthetic_pdf(text: str = "FangBridge Stirling synthetic") -> bytes:
    """PDF minimo valido per probe, nessun contenuto reale."""
    stream = f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, obj)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objs) + 1, xref))
    return bytes(out)


def stirling_status() -> dict[str, Any]:
    cfg = TOOLS["stirling-pdf-shadow"]
    return {"tool": "stirling-pdf-shadow", "installed": _exists(
        "stirling-pdf-shadow"), "version": cfg["version"],
        "jar_mb": round(cfg["jar"].stat().st_size / 1e6, 1)
        if cfg["jar"].exists() else None,
        "gate": cfg["gate"], "fallback": cfg["fallback"]}


def stirling_pdf_text(path: str, data_class: str = "internal",
                      timeout: int = 180) -> dict[str, Any]:
    """Job singolo on-demand: avvia server.jar loopback, pdf->text, spegne.

    Nessun daemon: processo figlio ucciso sempre (TERM/KILL gruppo).
    File locale max 50MB con header %PDF, output testo cappato.
    """
    guard_data_class("stirling-pdf-shadow", data_class)
    cfg = TOOLS["stirling-pdf-shadow"]
    if not _exists("stirling-pdf-shadow"):
        return {"tool": "stirling-pdf-shadow", "status": "blocked",
                "detail": "jar/JRE isolati non installati"}
    f = Path(path).expanduser()
    if not f.is_file() or f.stat().st_size > 50_000_000:
        raise GuardError("file PDF locale assente o >50MB")
    pdf = f.read_bytes()
    if not pdf.startswith(b"%PDF-"):
        raise GuardError("header PDF assente")
    port = 18087
    env = {k: v for k, v in os.environ.items()
           if not any(s in k.upper() for s in ("KEY", "TOKEN", "SECRET"))}
    env.update({"SERVER_PORT": str(port), "SECURITY_ENABLELOGIN": "false"})
    start = time.monotonic()
    proc = subprocess.Popen(
        [str(cfg["java"]), "-Xmx768m", "-jar", str(cfg["jar"]),
         f"--server.port={port}", "--server.address=127.0.0.1"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
        cwd="/tmp", start_new_session=True)
    peak = 0.0
    try:
        boot_ms = None
        while time.monotonic() - start < timeout:
            peak = max(peak, pss_tree_mb(proc.pid))
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/api/v1/info/status",
                        timeout=3) as resp:
                    if resp.status == 200:
                        boot_ms = round((time.monotonic() - start) * 1000)
                        break
            except Exception:
                time.sleep(1)
        if boot_ms is None:
            return {"tool": "stirling-pdf-shadow", "status": "blocked",
                    "detail": "boot timeout/exit", "pss_peak_mb": peak}
        boundary = uuid.uuid4().hex
        body = (f"--{boundary}\r\nContent-Disposition: form-data; "
                f'name="fileInput"; filename="input.pdf"\r\n'
                "Content-Type: application/pdf\r\n\r\n").encode() + pdf + \
            (f"\r\n--{boundary}\r\nContent-Disposition: form-data; "
             f'name="outputFormat"\r\n\r\ntxt'
             f"\r\n--{boundary}--\r\n").encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/v1/convert/pdf/text",
            data=body, method="POST",
            headers={"Content-Type":
                     f"multipart/form-data; boundary={boundary}"})
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = resp.read(OUTPUT_CAP)
                code = resp.status
        except urllib.error.HTTPError as exc:
            data, code = exc.read(2000), exc.code
        peak = max(peak, pss_tree_mb(proc.pid))
        text = data.decode("utf-8", "replace")
        return {"tool": "stirling-pdf-shadow", "status": "shadow_job",
                "exit_code": 0 if code == 200 else 1, "http_status": code,
                "boot_ms": boot_ms,
                "job_ms": round((time.monotonic() - t0) * 1000),
                "pss_peak_mb": peak, "text_chars": len(text),
                "text_head": text[:DISPLAY_CAP]}
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=15)
        except Exception:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass


def main(tool: str, argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=f"Fase245 {tool} shadow gated")
    ap.add_argument("action", choices=["status", "plan", "probe",
                                       "fetch", "run", "smoke"])
    ap.add_argument("arg", nargs="?", default="")
    ap.add_argument("--data-class", default="public")
    ap.add_argument("--allow-local", action="store_true")
    ap.add_argument("--operator-ok", action="store_true")
    ap.add_argument("--allow-domain", action="append", default=[],
                    help="dominio egress allowlist (ripetibile); "
                         "senza LLM upstream il run resta blocked")
    ap.add_argument("--timeout", type=int, default=120)
    ns = ap.parse_args(argv)
    try:
        if ns.action == "status":
            result: Any = (stirling_status()
                           if tool == "stirling-pdf-shadow" else status())
        elif ns.action == "plan":
            result = plan(tool, ns.data_class)
        elif tool == "browser-use-shadow" and ns.action == "probe":
            result = probe_browser_use()
        elif tool == "browser-use-shadow" and ns.action == "run":
            result = run_browser_use(ns.arg, ns.data_class, ns.operator_ok,
                                     tuple(ns.allow_domain))
        elif tool == "browser-use-shadow" and ns.action == "smoke":
            result = smoke_browser_use(
                ns.arg or "https://example.com/",
                tuple(ns.allow_domain), ns.data_class, ns.timeout)
        elif tool == "crawl4ai-shadow" and ns.action in ("probe", "fetch"):
            result = crawl4ai_fetch(ns.arg or "https://example.com/",
                                    ns.data_class, ns.allow_local,
                                    ns.timeout)
        elif tool == "stirling-pdf-shadow" and ns.action == "probe":
            result = stirling_status()
        elif tool == "stirling-pdf-shadow" and ns.action == "run":
            result = stirling_pdf_text(ns.arg, ns.data_class, ns.timeout)
        else:
            raise GuardError(f"{tool}: azione {ns.action} non ammessa")
    except GuardError as exc:
        print(json.dumps({"status": "guard_rejected", "detail": str(exc)},
                         ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as exc:  # sandbox guard/blocked: fail closed
        from fangbridge.browseruse_sandbox import (GuardError as
                                                   SandboxGuardError,
                                                   SandboxBlocked)
        if isinstance(exc, (SandboxGuardError, SandboxBlocked)):
            print(json.dumps({"status": "blocked",
                              "detail": str(exc)[:300]},
                             ensure_ascii=False), file=sys.stderr)
            return 3
        raise
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 3 if isinstance(result, dict) and \
        result.get("status") == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2:]))
