"""Fase261 — BrowserUse sandbox shadow: bwrap + systemd-user + egress proxy.

Il modello BrowserUse scrive Python eseguito in locale: quel codice e'
trattato come ostile. Architettura (dimostrata su local-host, doc261):

- bubblewrap: namespace user/mount/net/pid/ipc/uts/cgroup, FS selettivo
  read-only (/usr, /etc/ssl, /etc/fonts, Chrome, venv BrowserUse),
  home/repo/segreti assenti, job effimero 0700 bind su /job, env
  ripulita senza segreti, rete solo loopback (nessuna rotta, nessun
  DNS: /etc/resolv.conf non montato).
- systemd-run --user --scope: solo limiti risorse (MemoryMax/High,
  CPUQuota, TasksMax, LimitNOFILE). systemd da solo NON isola
  (ProtectHome/PrivateNetwork non enforced su local-host): mai fallback.
- Egress proxy FUORI dalla sandbox, in ascolto su unix socket nel job
  dir: dentro, un forwarder loopback 127.0.0.1:18080 lo espone a
  Chrome (--proxy-server) e al client LLM (base_url). Il proxy accetta
  solo CONNECT host:443 verso domini in allowlist esplicita, risolve
  lui il DNS, rifiuta se QUALSIASI risposta non e' IP globale
  (anti-rebinding/SSRF) e si connette all'IP validato (pinning, niente
  TOCTOU). HTTP in chiaro e altre porte: rifiutati.
- Chiave LLM mai dentro: dentro c'e' solo un dummy token per-job;
  il proxy inietta la chiave vera (host-only) verso l'upstream https
  configurato, solo POST /v1/chat/completions, modello in allowlist,
  cap richieste/byte. Nessun upstream configurato = LLM rifiutato.
- Preflight fail-closed a ogni run: bwrap, systemd user bus + scope
  probe, venv, Chrome. Qualsiasi check fallito = blocked, mai
  esecuzione fuori sandbox.
- Gate agente: task solo PUBLIC, allowlist domini non vuota, upstream
  LLM + modello + cap espliciti (decisione operator). Senza gate il run
  resta blocked con evidenza; smoke/negativi non usano LLM ne' chiavi.
  Mai cloud browser, login, cookie operator, CAPTCHA solver, proxy pay.

Stato: shadow opt-in, nessun residente/default/core-lite.
"""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import os
import re
import secrets
import select
import shutil
import signal
import socket
import ssl
import subprocess
import threading
import time
import urllib.parse
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

P1_VENV = Path("~/.local/share/fangbridge/p1/browser-use-1.0.12/venv")
CHROME_BIN = Path("/opt/google/chrome/google-chrome")
PROXY_PORT_INSIDE = 18080
OUTPUT_CAP = 65536
_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z]{2,63}$")
_SECRET_ENV_HINTS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")


class SandboxBlocked(RuntimeError):
    """Preflight/gate fallito: nessuna esecuzione, mai fallback."""


class GuardError(ValueError):
    pass


@dataclass(frozen=True)
class LlmUpstream:
    """Upstream LLM host-only. La chiave non entra mai nella sandbox."""

    base_url: str  # https://host[/prefix], senza credenziali
    api_key: str = field(repr=False)
    allowed_models: tuple[str, ...] = ()
    max_requests: int = 20
    max_request_bytes: int = 1_000_000
    max_response_bytes: int = 4_000_000
    timeout_s: float = 120.0

    def validate(self) -> None:
        p = urllib.parse.urlparse(self.base_url)
        if p.scheme != "https" or not p.hostname or p.username \
                or p.password or p.port not in (None, 443):
            raise GuardError("upstream LLM: solo https host[:443] "
                             "senza credenziali")
        if not self.api_key or not self.allowed_models:
            raise GuardError("upstream LLM: chiave e modelli "
                             "allowlist obbligatori (gate operator)")
        if self.max_requests < 1 or self.max_request_bytes < 1024 \
                or self.max_response_bytes < 1024:
            raise GuardError("upstream LLM: cap non validi")


@dataclass(frozen=True)
class SandboxConfig:
    allowed_domains: tuple[str, ...] = ()
    timeout_s: int = 180
    memory_max_mb: int = 900
    memory_high_mb: int = 700
    cpu_quota_percent: int = 150
    tasks_max: int = 256
    max_connect: int = 64
    max_concurrent: int = 16
    max_bytes_per_conn: int = 20_000_000
    llm: LlmUpstream | None = None
    venv_path: Path = P1_VENV
    chrome_path: Path = CHROME_BIN
    job_parent: Path = Path(
        "~/.local/share/fangbridge/browseruse-jobs")

    def validate(self) -> None:
        for d in self.allowed_domains:
            validate_domain(d)
        if self.llm is not None:
            self.llm.validate()
        if not (10 <= self.timeout_s <= 1800):
            raise GuardError("timeout_s fuori range 10..1800")
        if not (128 <= self.memory_max_mb <= 2048) \
                or not (64 <= self.memory_high_mb
                        <= self.memory_max_mb):
            raise GuardError("limiti memoria non validi")
        if not (8 <= self.tasks_max <= 1024) \
                or not (10 <= self.cpu_quota_percent <= 400):
            raise GuardError("limiti cpu/tasks non validi")


def validate_domain(domain: str) -> str:
    d = str(domain or "").strip().lower().rstrip(".")
    if not _DOMAIN_RE.match(d) or d.endswith(
            (".local", ".internal", ".home", ".lan")):
        raise GuardError(f"dominio non ammesso: {domain!r}")
    try:
        ipaddress.ip_address(d)
    except ValueError:
        return d
    raise GuardError(f"IP letterale non ammesso in allowlist: {d}")


def domain_allowed(host: str, allowed: tuple[str, ...]) -> bool:
    """Match esatto o sottodominio di un dominio in allowlist."""
    h = str(host or "").strip().lower().rstrip(".")
    if not h or not allowed:
        return False
    return any(h == d or h.endswith("." + d) for d in allowed)


Resolver = Callable[[str], list[str]]
Connector = Callable[[str, int, str], socket.socket]
LlmTransport = Callable[
    [LlmUpstream, bytes, dict[str, str]],
    tuple[int, dict[str, str], bytes]]


def default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    return sorted({str(info[4][0]) for info in infos})


def resolve_global(host: str,
                   resolver: Resolver = default_resolver) -> list[str]:
    """Risolve host-side; rifiuta se anche una sola risposta non e'
    globale (loopback/privata/link-local/Tailscale CGNAT/metadata)."""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if not ip.is_global:
            raise GuardError(f"IP non globale rifiutato: {host}")
        return [host]
    answers = resolver(host)
    if not answers:
        raise GuardError(f"DNS senza risposte: {host}")
    for answer in answers:
        addr = ipaddress.ip_address(answer)
        if not addr.is_global:
            raise GuardError(
                f"DNS rebinding/SSRF: {host} -> IP non globale")
    return answers


def _default_connector(ip: str, port: int, host: str) -> socket.socket:
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.settimeout(15)
    sock.connect((ip, port))
    return sock


def _default_llm_transport(
        upstream: LlmUpstream, body: bytes,
        headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
    """HTTPS verso IP validato/pinnato, SNI+certificato sull'host."""
    p = urllib.parse.urlparse(upstream.base_url)
    host = str(p.hostname)
    ip = resolve_global(host)[0]
    raw = _default_connector(ip, 443, host)
    context = ssl.create_default_context()
    tls = context.wrap_socket(raw, server_hostname=host)
    path = (p.path.rstrip("/") + "/chat/completions") or \
        "/chat/completions"
    conn = http.client.HTTPConnection(host, 443,
                                      timeout=upstream.timeout_s)
    conn.sock = tls
    try:
        conn.request("POST", path, body=body, headers=headers)
        resp = conn.getresponse()
        data = resp.read(upstream.max_response_bytes + 1)
        out_headers = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, out_headers, data
    finally:
        conn.close()


class EgressProxy:
    """Proxy egress host-side su unix socket. Vedi docstring modulo.

    Eventi audit: solo kind/host/decisione/motivo, mai header, chiavi,
    task o contenuti.
    """

    def __init__(self, config: SandboxConfig, *,
                 resolver: Resolver = default_resolver,
                 connector: Connector = _default_connector,
                 llm_transport: LlmTransport = _default_llm_transport,
                 ) -> None:
        config.validate()
        self.config = config
        self.resolver = resolver
        self.connector = connector
        self.llm_transport = llm_transport
        self.dummy_token = "dummy-" + secrets.token_urlsafe(24)
        self.events: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self._connect_count = 0
        self._llm_count = 0
        self._sem = threading.BoundedSemaphore(config.max_concurrent)
        self._server: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    # -- lifecycle -------------------------------------------------
    def start(self, socket_path: Path) -> None:
        if socket_path.exists():
            socket_path.unlink()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(socket_path))
        os.chmod(socket_path, 0o600)
        server.listen(64)
        server.settimeout(0.5)
        self._server = server
        self._thread = threading.Thread(target=self._serve,
                                        daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    def _serve(self) -> None:
        assert self._server is not None
        while not self._stopping.is_set():
            try:
                conn, _ = self._server.accept()
            except (socket.timeout, TimeoutError):
                continue
            except OSError:
                return
            if not self._sem.acquire(blocking=False):
                self._event("connect", "", "rejected",
                            "concurrency cap")
                self._reply(conn, 429, b"concurrency cap")
                conn.close()
                continue
            threading.Thread(target=self._handle_guarded,
                             args=(conn,), daemon=True).start()

    def _handle_guarded(self, conn: socket.socket) -> None:
        try:
            self._handle(conn)
        except Exception:  # proxy non deve mai cadere per un client
            try:
                self._reply(conn, 502, b"egress error")
            except Exception:
                pass
        finally:
            try:
                conn.close()
            except OSError:
                pass
            self._sem.release()

    def _event(self, kind: str, host: str, decision: str,
               reason: str = "") -> None:
        with self._lock:
            if len(self.events) < 500:
                self.events.append({"kind": kind, "host": host[:253],
                                    "decision": decision,
                                    "reason": reason[:120]})

    @staticmethod
    def _reply(conn: socket.socket, code: int, body: bytes) -> None:
        reason = {200: "OK", 400: "Bad Request", 403: "Forbidden",
                  413: "Payload Too Large", 429: "Too Many Requests",
                  502: "Bad Gateway"}.get(code, "Error")
        conn.sendall(
            f"HTTP/1.1 {code} {reason}\r\nContent-Length: "
            f"{len(body)}\r\nConnection: close\r\n\r\n".encode()
            + body)

    @staticmethod
    def _read_headers(conn: socket.socket) -> tuple[bytes, bytes]:
        data = b""
        while b"\r\n\r\n" not in data:
            if len(data) > 65536:
                raise GuardError("header troppo grande")
            chunk = conn.recv(16384)
            if not chunk:
                raise GuardError("connessione chiusa")
            data += chunk
        head, _, rest = data.partition(b"\r\n\r\n")
        return head, rest

    # -- request handling ------------------------------------------
    def _handle(self, conn: socket.socket) -> None:
        conn.settimeout(30)
        head, rest = self._read_headers(conn)
        lines = head.decode("iso-8859-1").split("\r\n")
        parts = lines[0].split(" ")
        if len(parts) != 3:
            self._reply(conn, 400, b"bad request line")
            return
        method, target, _version = parts
        headers: dict[str, str] = {}
        for line in lines[1:]:
            name, sep, value = line.partition(":")
            if sep:
                headers[name.strip().lower()] = value.strip()
        if method == "CONNECT":
            self._handle_connect(conn, target)
        elif method == "POST" and target == "/v1/chat/completions":
            self._handle_llm(conn, headers, rest)
        else:
            # HTTP in chiaro (absolute-form), altri metodi/path: no.
            self._event("http", target[:120], "rejected",
                        "only CONNECT :443 and LLM POST")
            self._reply(conn, 403, b"egress denied")

    def _handle_connect(self, conn: socket.socket,
                        target: str) -> None:
        host, sep, port_s = target.rpartition(":")
        host = host.strip("[]").lower().rstrip(".")
        if not sep or port_s != "443" or not host:
            self._event("connect", host, "rejected",
                        "only https port 443")
            self._reply(conn, 403, b"only CONNECT host:443")
            return
        if host in ("localhost",) or host.endswith(
                (".local", ".internal", ".home", ".lan")):
            self._event("connect", host, "rejected", "local host")
            self._reply(conn, 403, b"local host denied")
            return
        if not domain_allowed(host, self.config.allowed_domains):
            self._event("connect", host, "rejected",
                        "not in domain allowlist")
            self._reply(conn, 403, b"domain not allowlisted")
            return
        with self._lock:
            self._connect_count += 1
            count = self._connect_count
        if count > self.config.max_connect:
            self._event("connect", host, "rejected", "connect cap")
            self._reply(conn, 429, b"connect cap")
            return
        try:
            ips = resolve_global(host, self.resolver)
        except (GuardError, OSError, ValueError) as exc:
            self._event("connect", host, "rejected",
                        f"resolution: {type(exc).__name__}")
            self._reply(conn, 403, b"resolution denied")
            return
        upstream: socket.socket | None = None
        last_error: Exception | None = None
        for ip in ips:
            try:
                upstream = self.connector(ip, 443, host)
                break
            except OSError as exc:
                last_error = exc
        if upstream is None:
            self._event("connect", host, "rejected",
                        f"upstream connect: "
                        f"{type(last_error).__name__}")
            self._reply(conn, 502, b"upstream connect failed")
            return
        self._event("connect", host, "allowed", "https443 allowlist")
        conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        self._relay(conn, upstream)

    def _relay(self, client: socket.socket,
               upstream: socket.socket) -> None:
        cap = self.config.max_bytes_per_conn
        moved = 0
        sockets = [client, upstream]
        try:
            while moved <= cap:
                readable, _, _ = select.select(sockets, [], [], 30)
                if not readable:
                    return
                for src in readable:
                    data = src.recv(65536)
                    if not data:
                        return
                    moved += len(data)
                    if moved > cap:
                        return
                    dst = upstream if src is client else client
                    dst.sendall(data)
        except OSError:
            return
        finally:
            try:
                upstream.close()
            except OSError:
                pass

    def _handle_llm(self, conn: socket.socket,
                    headers: dict[str, str], rest: bytes) -> None:
        upstream_cfg = self.config.llm
        auth = headers.get("authorization", "")
        if upstream_cfg is None:
            self._event("llm", "", "rejected",
                        "no LLM upstream configured (gate)")
            self._reply(conn, 403, b"llm upstream not configured")
            return
        if not secrets.compare_digest(
                auth, f"Bearer {self.dummy_token}"):
            self._event("llm", "", "rejected", "bad dummy token")
            self._reply(conn, 403, b"bad dummy token")
            return
        try:
            length = int(headers.get("content-length", ""))
        except ValueError:
            self._reply(conn, 400, b"content-length required")
            return
        if length < 0 or length > upstream_cfg.max_request_bytes:
            self._event("llm", "", "rejected", "request byte cap")
            self._reply(conn, 413, b"request too large")
            return
        body = rest
        while len(body) < length:
            chunk = conn.recv(min(65536, length - len(body)))
            if not chunk:
                self._reply(conn, 400, b"truncated body")
                return
            body += chunk
        body = body[:length]
        try:
            payload = json.loads(body)
            model = str(payload.get("model", ""))
        except (ValueError, AttributeError):
            self._reply(conn, 400, b"json body required")
            return
        if model not in upstream_cfg.allowed_models:
            self._event("llm", model[:80], "rejected",
                        "model not allowlisted")
            self._reply(conn, 403, b"model not allowlisted")
            return
        with self._lock:
            self._llm_count += 1
            count = self._llm_count
        if count > upstream_cfg.max_requests:
            self._event("llm", model[:80], "rejected",
                        "request count cap")
            self._reply(conn, 429, b"llm request cap")
            return
        # Chiave vera iniettata solo qui, host-side; mai loggata.
        out_headers = {
            "Authorization": f"Bearer {upstream_cfg.api_key}",
            "Content-Type": "application/json",
            "Accept": headers.get("accept", "application/json"),
        }
        try:
            status, resp_headers, resp_body = self.llm_transport(
                upstream_cfg, body, out_headers)
        except Exception as exc:
            self._event("llm", model[:80], "rejected",
                        f"upstream: {type(exc).__name__}")
            self._reply(conn, 502, b"llm upstream error")
            return
        if len(resp_body) > upstream_cfg.max_response_bytes:
            self._event("llm", model[:80], "rejected",
                        "response byte cap")
            self._reply(conn, 502, b"llm response too large")
            return
        self._event("llm", model[:80], "allowed",
                    f"upstream status {status}")
        content_type = resp_headers.get(
            "content-type", "application/json")
        conn.sendall(
            f"HTTP/1.1 {status} Upstream\r\nContent-Type: "
            f"{content_type}\r\nContent-Length: {len(resp_body)}\r\n"
            "Connection: close\r\n\r\n".encode() + resp_body)


def sandbox_env(dummy_token: str) -> dict[str, str]:
    """Env completa dentro la sandbox: nessun segreto, solo dummy."""
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": "/job/home",
        "TMPDIR": "/job/tmp",
        "XDG_CACHE_HOME": "/job/home/.cache",
        "XDG_CONFIG_HOME": "/job/home/.config",
        "XDG_RUNTIME_DIR": "/job/run",
        "LANG": "C.UTF-8",
        "TZ": "UTC",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "DO_NOT_TRACK": "1",
        "ANONYMIZED_TELEMETRY": "false",
        "BH_TELEMETRY": "0",
        "BROWSER_USE_NO_UPDATE_CHECK": "1",
        "BROWSER_USE_AUTO_LOGIN": "false",
        "BROWSER_USE_CONFIG_DIR": "/job/home/.config/browseruse",
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=/job/run/no-bus",
        # Dummy per-job: inutile fuori, il proxy muore col job.
        "OPENAI_API_KEY": dummy_token,
        "OPENAI_BASE_URL":
            f"http://127.0.0.1:{PROXY_PORT_INSIDE}/v1",
        "FANG_LLM_DUMMY_TOKEN": dummy_token,
        "FANG_PROXY_SOCKET": "/job/proxy.sock",
        "FANG_PROXY_PORT": str(PROXY_PORT_INSIDE),
    }


def assert_env_clean(env: dict[str, str], dummy_token: str) -> None:
    for name, value in env.items():
        if any(hint in name.upper() for hint in _SECRET_ENV_HINTS) \
                and value != dummy_token:
            raise GuardError(f"env sandbox con segreto: {name}")


_CHROME_WRAPPER = """#!/bin/sh
# Wrapper Chrome dentro sandbox: proxy egress obbligatorio, niente
# QUIC/UDP, profilo effimero nel job. --no-sandbox e' solo il SUID
# sandbox di Chrome (incompatibile con user namespace bwrap): il
# confinamento e' bwrap+netns, dimostrato dai negative test.
exec /opt/google/chrome/google-chrome \\
  --no-sandbox --disable-gpu --disable-dev-shm-usage \\
  --disable-crash-reporter --disable-extensions --disable-sync \\
  --disable-quic --no-first-run --no-default-browser-check \\
  --password-store=basic --mute-audio \\
  --proxy-server=http://127.0.0.1:__PORT__ \\
  --proxy-bypass-list='127.0.0.1;localhost' \\
  "$@"
"""


def build_bwrap_argv(config: SandboxConfig, job_dir: Path,
                     dummy_token: str,
                     inner_argv: list[str]) -> list[str]:
    """Argv bwrap: FS selettivo ro, job rw, rete loopback-only."""
    env = sandbox_env(dummy_token)
    assert_env_clean(env, dummy_token)
    argv: list[str] = [
        "bwrap", "--unshare-all", "--die-with-parent",
        "--new-session", "--clearenv", "--hostname", "sandbox",
        "--cap-drop", "ALL",
    ]
    for name, value in sorted(env.items()):
        argv += ["--setenv", name, value]
    argv += [
        "--ro-bind", "/usr", "/usr",
        "--symlink", "usr/bin", "/bin",
        "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64",
        "--symlink", "usr/sbin", "/sbin",
        "--ro-bind", "/etc/ssl", "/etc/ssl",
        "--ro-bind", "/etc/fonts", "/etc/fonts",
        "--ro-bind", str(job_dir / "machine-id"), "/etc/machine-id",
        "--proc", "/proc",
        "--dev", "/dev",
        "--size", str(256 * 1024 * 1024), "--tmpfs", "/dev/shm",
        "--size", str(128 * 1024 * 1024), "--tmpfs", "/tmp",
        "--dir", "/home",
        "--dir", "/opt", "--dir", "/opt/google",
        "--ro-bind", str(config.chrome_path.parent),
        "/opt/google/chrome",
        "--ro-bind", str(config.venv_path.expanduser()),
        "/opt/browseruse-venv",
        "--bind", str(job_dir), "/job",
        "--chdir", "/job",
        "--uid", str(os.getuid()), "--gid", str(os.getgid()),
        "--",
    ]
    return argv + inner_argv


def build_systemd_argv(config: SandboxConfig, unit: str,
                       inner_argv: list[str]) -> list[str]:
    """Solo limiti risorse: l'isolamento e' bwrap, non systemd."""
    return [
        "systemd-run", "--user", "--scope", "--collect", "--quiet",
        f"--unit={unit}",
        "-p", f"MemoryMax={config.memory_max_mb}M",
        "-p", f"MemoryHigh={config.memory_high_mb}M",
        "-p", f"CPUQuota={config.cpu_quota_percent}%",
        "-p", f"TasksMax={config.tasks_max}",
        "--",
        # prlimit: hard limits ereditati (scope non accetta
        # LimitNOFILE); TasksMax/Memory/CPU restano systemd.
        "prlimit", "--nofile=1024:1024", "--core=0:0",
        "--fsize=268435456:268435456", "--",
    ] + inner_argv


def _user_bus_env() -> dict[str, str]:
    env = dict(os.environ)
    runtime = env.get("XDG_RUNTIME_DIR") or \
        f"/run/user/{os.getuid()}"
    env["XDG_RUNTIME_DIR"] = runtime
    env.setdefault("DBUS_SESSION_BUS_ADDRESS",
                   f"unix:path={runtime}/bus")
    return env


def preflight(config: SandboxConfig) -> dict[str, Any]:
    """Fail-closed: ogni check deve passare prima di qualsiasi run."""
    config.validate()
    checks: dict[str, bool] = {}
    checks["bwrap"] = shutil.which("bwrap") is not None
    checks["systemd_run"] = shutil.which("systemd-run") is not None
    checks["prlimit"] = shutil.which("prlimit") is not None
    checks["venv_python"] = (
        config.venv_path.expanduser() / "bin" / "python").exists()
    checks["chrome"] = config.chrome_path.exists()
    env = _user_bus_env()
    checks["user_bus"] = Path(
        env["XDG_RUNTIME_DIR"], "bus").exists()
    checks["systemd_scope_probe"] = False
    if checks["systemd_run"] and checks["user_bus"]:
        try:
            probe = subprocess.run(
                ["systemd-run", "--user", "--scope", "--collect",
                 "--quiet", "-p", "MemoryMax=64M", "-p",
                 "TasksMax=16", "--", "/bin/true"],
                capture_output=True, text=True, timeout=20, env=env)
            checks["systemd_scope_probe"] = probe.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            checks["systemd_scope_probe"] = False
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise SandboxBlocked(
            "preflight fail-closed, checks falliti: "
            + ",".join(failed))
    return {"checks": checks, "ok": True}


def _pss_tree_mb(root_pid: int) -> float:
    ppid: dict[int, int] = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text(errors="ignore")
            ppid[int(entry.name)] = int(
                stat.rsplit(")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            continue
    total_kb, frontier, seen = 0, [root_pid], set()
    while frontier:
        pid = frontier.pop()
        if pid in seen:
            continue
        seen.add(pid)
        try:
            for line in Path(f"/proc/{pid}/smaps_rollup").read_text(
                    errors="ignore").splitlines():
                if line.startswith("Pss:"):
                    total_kb += int(line.split()[1])
                    break
        except OSError:
            pass
        frontier += [p for p, parent in ppid.items()
                     if parent == pid]
    return round(total_kb / 1024, 1)


def _cgroup_peak_mb(unit: str, env: dict[str, str]) -> float | None:
    try:
        out = subprocess.run(
            ["systemctl", "--user", "show", unit, "-p",
             "ControlGroup", "--value"],
            capture_output=True, text=True, timeout=10, env=env)
        group = out.stdout.strip()
        if not group:
            return None
        peak = Path("/sys/fs/cgroup" + group,
                    "memory.peak").read_text().strip()
        return round(int(peak) / (1024 * 1024), 1)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _stop_unit(unit: str, env: dict[str, str]) -> None:
    for argv in (["systemctl", "--user", "stop", unit],
                 ["systemctl", "--user", "kill", "--signal=KILL",
                  unit]):
        try:
            subprocess.run(argv, capture_output=True, text=True,
                           timeout=15, env=env)
        except (OSError, subprocess.TimeoutExpired):
            pass


def run_sandboxed(inner_argv: list[str], config: SandboxConfig, *,
                  files: dict[str, str] | None = None,
                  keep_job: bool = False) -> dict[str, Any]:
    """Esegue inner_argv nella sandbox. Mai fallback fuori sandbox.

    files: file testuali scritti nel job dir 0700 (visibili /job/...).
    Ritorna exit/latenza/PSS picco/cgroup peak/eventi proxy/orfani.
    """
    pf = preflight(config)
    parent = config.job_parent.expanduser()
    parent.mkdir(parents=True, exist_ok=True)
    os.chmod(parent, 0o700)
    job_dir = parent / f"job-{uuid.uuid4().hex[:12]}"
    job_dir.mkdir(mode=0o700)
    os.chmod(job_dir, 0o700)
    proxy = EgressProxy(config)
    unit = f"fang-browseruse-{uuid.uuid4().hex[:12]}.scope"
    env = _user_bus_env()
    start = time.monotonic()
    peak_pss = 0.0
    timed_out = False
    stdout = stderr = ""
    exit_code: int | None = None
    cgroup_peak: float | None = None
    try:
        for sub in ("home", "tmp", "run", "profile", "workspace"):
            (job_dir / sub).mkdir(mode=0o700)
        (job_dir / "machine-id").write_text(
            uuid.uuid4().hex + "\n", encoding="utf-8")
        wrapper = job_dir / "chrome-wrapper"
        wrapper.write_text(_CHROME_WRAPPER.replace(
            "__PORT__", str(PROXY_PORT_INSIDE)), encoding="utf-8")
        os.chmod(wrapper, 0o700)
        for name, content in (files or {}).items():
            if "/" in name or name in ("", ".", ".."):
                raise GuardError(f"nome file job non valido: {name}")
            path = job_dir / name
            path.write_text(content, encoding="utf-8")
            os.chmod(path, 0o600)
        proxy.start(job_dir / "proxy.sock")
        argv = build_systemd_argv(
            config, unit,
            build_bwrap_argv(config, job_dir, proxy.dummy_token,
                             inner_argv))
        proc = subprocess.Popen(
            argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=env, start_new_session=True)
        try:
            while True:
                peak_pss = max(peak_pss, _pss_tree_mb(proc.pid))
                try:
                    stdout, stderr = proc.communicate(timeout=0.1)
                    break
                except subprocess.TimeoutExpired:
                    if time.monotonic() - start > config.timeout_s:
                        timed_out = True
                        _stop_unit(unit, env)
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except OSError:
                            pass
                        stdout, stderr = proc.communicate(timeout=15)
                        break
        except BaseException:
            _stop_unit(unit, env)
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            raise
        exit_code = proc.returncode
        cgroup_peak = _cgroup_peak_mb(unit, env)
        # Orfani: figli detached restano nella scope cgroup; stop
        # esplicito sempre, poi verifica unit non attiva.
        _stop_unit(unit, env)
        orphan_check = subprocess.run(
            ["systemctl", "--user", "is-active", unit],
            capture_output=True, text=True, timeout=10, env=env)
        orphans_alive = orphan_check.stdout.strip() == "active"
        return {
            "status": "timeout" if timed_out else "completed",
            "exit_code": exit_code,
            "latency_ms": round((time.monotonic() - start) * 1000),
            "pss_peak_mb": peak_pss,
            "cgroup_memory_peak_mb": cgroup_peak,
            "stdout": (stdout or "")[:OUTPUT_CAP],
            "stderr_tail": (stderr or "")[-2000:],
            "proxy_events": list(proxy.events),
            "orphans_alive": orphans_alive,
            "job_dir_mode": oct(job_dir.stat().st_mode & 0o777),
            "preflight": pf,
            "unit": unit,
        }
    finally:
        proxy.stop()
        _stop_unit(unit, env)
        if not keep_job:
            shutil.rmtree(job_dir, ignore_errors=True)


_INSIDE_RUNNER = r'''
"""Runner dentro la sandbox: forwarder loopback -> unix proxy socket,
poi smoke BrowserUse/Chrome o agente. Nessun segreto qui dentro."""
import asyncio, json, os, socket, subprocess, sys, threading
import urllib.request

PORT = int(os.environ.get("FANG_PROXY_PORT", "18080"))
SOCK = os.environ.get("FANG_PROXY_SOCKET", "/job/proxy.sock")

def _pipe(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                return
            dst.sendall(data)
    except OSError:
        return
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

def start_forwarder():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", PORT))
    server.listen(64)
    def serve():
        while True:
            try:
                client, _ = server.accept()
            except OSError:
                return
            def handle(c=client):
                try:
                    upstream = socket.socket(socket.AF_UNIX,
                                             socket.SOCK_STREAM)
                    upstream.connect(SOCK)
                except OSError:
                    c.close()
                    return
                threading.Thread(target=_pipe, args=(c, upstream),
                                 daemon=True).start()
                _pipe(upstream, c)
            threading.Thread(target=handle, daemon=True).start()
    threading.Thread(target=serve, daemon=True).start()
    return server

def browser_kwargs(cfg):
    return dict(
        headless=True, user_data_dir="/job/profile",
        executable_path="/job/chrome-wrapper",
        # captcha_solver: solo cloud in BU 1.0; locale non esiste
        allowed_domains=cfg["allowed_domains"],
        block_ip_addresses=True)

async def smoke(cfg):
    from browser_use import Browser
    out = {"mode": "smoke"}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": f"http://127.0.0.1:{PORT}",
         "https": f"http://127.0.0.1:{PORT}"}))
    try:
        with opener.open(cfg["url"], timeout=30) as resp:
            body = resp.read(65536)
            out["proxy_https_status"] = resp.status
            out["proxy_https_bytes"] = len(body)
    except Exception as exc:
        out["proxy_https_error"] = type(exc).__name__
    try:
        proc = subprocess.run(
            ["/job/chrome-wrapper", "--headless=new",
             "--user-data-dir=/job/profile-chrome",
             "--dump-dom", cfg["url"]],
            capture_output=True, text=True, timeout=60)
        out["chrome_exit"] = proc.returncode
        out["chrome_dom_chars"] = len(proc.stdout)
        out["chrome_stderr_tail"] = proc.stderr[-500:]
    except Exception as exc:
        out["chrome_error"] = type(exc).__name__
    browser = Browser("chromium", **browser_kwargs(cfg))
    try:
        await browser.start()
        out["browseruse_browser_started"] = True
    except Exception as exc:
        out["browseruse_browser_started"] = False
        out["browseruse_error"] = type(exc).__name__
    finally:
        try:
            await browser.stop()
        except Exception:
            pass
    print(json.dumps(out))

async def agent(cfg):
    from browser_use import Agent, Browser
    from browser_use.llm import ChatOpenAI
    llm = ChatOpenAI(
        cfg["model"],
        api_key=os.environ["FANG_LLM_DUMMY_TOKEN"],
        base_url=f"http://127.0.0.1:{PORT}/v1")
    browser = Browser("chromium", **browser_kwargs(cfg))
    task = cfg["task"]
    runner = Agent(task, llm=llm, browser=browser, web_search=False,
                   judge=False, highlight_actions=False,
                   workspace="/job/workspace")
    result = await runner.run(max_steps=cfg["max_steps"],
                              timeout=cfg["timeout_s"])
    final = ""
    try:
        final = str(result.final_result() or "")
    except Exception:
        final = ""
    print(json.dumps({"mode": "agent", "final_chars": len(final),
                      "final_head": final[:4000]}))

def main():
    with open("/job/task.json", encoding="utf-8") as handle:
        cfg = json.load(handle)
    start_forwarder()
    if cfg["mode"] == "smoke":
        asyncio.run(smoke(cfg))
    elif cfg["mode"] == "agent":
        asyncio.run(agent(cfg))
    else:
        raise SystemExit(f"mode ignoto {cfg['mode']}")

if __name__ == "__main__":
    main()
'''


def _inside_argv() -> list[str]:
    return ["/opt/browseruse-venv/bin/python",
            "/job/inside_runner.py"]


def run_browseruse_smoke(url: str,
                         allowed_domains: tuple[str, ...], *,
                         timeout_s: int = 180) -> dict[str, Any]:
    """Smoke PUBLIC senza LLM/chiavi: proxy https + Chrome + Browser
    BrowserUse locale dentro sandbox. URL https in allowlist."""
    from fangbridge.external_tools_shadow import validate_public_url
    validate_public_url(url)
    host = str(urllib.parse.urlparse(url).hostname or "")
    if not domain_allowed(host, allowed_domains):
        raise GuardError("smoke: host URL fuori allowlist")
    config = SandboxConfig(allowed_domains=allowed_domains,
                           timeout_s=timeout_s)
    task = {"mode": "smoke", "url": url,
            "allowed_domains": list(allowed_domains)}
    result = run_sandboxed(
        _inside_argv(), config,
        files={"inside_runner.py": _INSIDE_RUNNER,
               "task.json": json.dumps(task)})
    result["tool"] = "browser-use-shadow"
    result["kind"] = "sandbox_smoke_no_llm"
    return result


def run_browseruse_agent(task: str, *,
                         allowed_domains: tuple[str, ...],
                         llm: LlmUpstream | None,
                         model: str = "",
                         max_steps: int = 20,
                         timeout_s: int = 600) -> dict[str, Any]:
    """Agente BrowserUse PUBLIC in sandbox, solo con gate completo.

    Gate (decisione operator): allowlist domini esplicita, upstream LLM
    con chiave host-only, modello in allowlist, cap richieste/byte.
    Senza gate: blocked con evidenza, nessuna esecuzione.
    """
    task_sha = hashlib.sha256(task.encode()).hexdigest()[:16]
    missing: list[str] = []
    if not allowed_domains:
        missing.append("allowed_domains")
    if llm is None:
        missing.append("llm_upstream")
    elif not model or model not in llm.allowed_models:
        missing.append("model_allowlist")
    if missing:
        return {"tool": "browser-use-shadow", "status": "blocked",
                "detail": "gate operator incompleto: "
                          + ",".join(missing)
                          + "; sandbox pronta, agente non eseguito",
                "task_sha256": task_sha,
                "data_class": "public"}
    assert llm is not None
    config = SandboxConfig(allowed_domains=allowed_domains,
                           timeout_s=timeout_s, llm=llm)
    payload = {"mode": "agent", "task": task, "model": model,
               "allowed_domains": list(allowed_domains),
               "max_steps": max_steps,
               "timeout_s": max(30, timeout_s - 60)}
    result = run_sandboxed(
        _inside_argv(), config,
        files={"inside_runner.py": _INSIDE_RUNNER,
               "task.json": json.dumps(payload)})
    result["tool"] = "browser-use-shadow"
    result["kind"] = "sandbox_agent_public"
    result["task_sha256"] = task_sha
    return result


def sandbox_status() -> dict[str, Any]:
    """Stato shadow senza eseguire nulla (preflight leggero)."""
    venv = P1_VENV.expanduser()
    return {
        "tool": "browser-use-shadow", "state": "shadow",
        "resident": False, "default": False,
        "sandbox": "bwrap+systemd-user-limits+egress-proxy-unix",
        "venv_installed": (venv / "bin" / "python").exists(),
        "chrome_installed": CHROME_BIN.exists(),
        "bwrap": shutil.which("bwrap") is not None,
        "agent_gate": "PUBLIC + domain allowlist + LLM upstream/"
                      "model/cap operator; mai cloud/login/cookie/"
                      "CAPTCHA",
        "fallback": "playwright-public",
    }
