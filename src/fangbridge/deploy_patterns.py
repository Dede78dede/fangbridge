"""Fase258 — pattern Gocker utili, shadow/documentale, deterministici locali.

Report 256: nessun Gocker/Docker da installare su local-host (boracomet/gocker
observe su macchina separata, lunguini/gocker e TUI/log scartati per
local-host). Qui vivono solo i pattern, reimplementati stdlib zero-token:

- deploy plan/diff: manifest dichiarativo senza segreti, diff redatto
  con hash, apply mai automatico (gate operator, nessun auto-deploy);
- health-gated rollback plan: probe valutate in modo puro, rollback
  solo proposto e gated, nessuna azione distruttiva automatica;
- preview effimera: TTL limitato, dati sintetici obbligatori, solo
  loopback, cleanup dichiarato;
- systemd socket activation: template .socket/.service generato come
  testo, nessun daemon installato o abilitato di default;
- PSS completo: scenari idle/carico/build con pannello+runtime+app,
  completezza dichiarata, mai confronto sul solo processo principale;
- profili sandbox dichiarativi shared/hybrid/full onesti: shared=bwrap
  proxy-only, hybrid=Podman rootless opt-in senza socket, full=macchina
  separata (non fingere microVM su hardware locale).

Invarianti fail-closed: socket Docker vietato in ogni superficie,
valori segreto mai accettati ne' riecheggiati (solo nomi env + hash),
target solo loopback, auto-apply/auto-deploy rifiutati per costruzione.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "fangbridge.deploy-patterns/1"
MANIFEST_SCHEMA = "fangbridge.deploy-manifest/1"
STATE = "shadow"
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}
RUNTIMES = {"systemd-user", "loopback-http", "static"}
TTL_MIN_S = 60
TTL_MAX_S = 86_400
RAM_TOTAL_MB = 3_420  # local-host, misurato Fase257
PSS_CATEGORIES = ("panel", "runtime", "app", "build")
PSS_SCENARIOS = ("idle", "load", "build")

NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,40}$")
ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,60}$")
SECRET_KEY_RE = re.compile(
    r"(secret|credential|password|passwd|token|api[_-]?key|private[_-]?key)",
    re.IGNORECASE)
SECRET_VALUE_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|Bearer\s+[A-Za-z0-9._-]{16,})")
DOCKER_SOCKET_RE = re.compile(
    r"(docker\.sock|/run/docker|DOCKER_HOST|podman\.sock|containerd\.sock)",
    re.IGNORECASE)
SHELL_META_RE = re.compile(r"[;&|`$<>\n\r]")

SANDBOX_PROFILES: dict[str, dict[str, Any]] = {
    "shared": {
        "isolation": "bwrap",
        "available_on_local_host": True,
        "network": "egress-proxy-allowlist-only",
        "filesystem": "workspace-selezionato",
        "secrets": "dummy-token-interno, veri solo processo esterno",
        "docker_socket": False,
        "secret_forward": False,
        "ram_cap_mb": 700,
        "maps_to_existing": ["osservazione", "controllato", "public-web"],
    },
    "hybrid": {
        "isolation": "podman-rootless-opt-in",
        "available_on_local_host": True,
        "network": "none-or-egress-proxy-allowlist",
        "filesystem": "mount-minimi-dichiarati",
        "secrets": "mai in immagine/env, dummy-token-interno",
        "docker_socket": False,
        "secret_forward": False,
        "ram_cap_mb": 900,
        "maps_to_existing": ["controllato"],
        "gate": "opt-in per task, gate operator oltre 900 MB",
    },
    "full": {
        "isolation": "macchina-separata-o-vm",
        "available_on_local_host": False,
        "network": "dichiarata-sulla-macchina-separata",
        "filesystem": "separato",
        "secrets": "mai sincronizzati da locale",
        "docker_socket": False,
        "secret_forward": False,
        "ram_cap_mb": None,
        "maps_to_existing": [],
        "gate": "nessuna microVM hardware locale: non fingere isolamento",
    },
}


class DeployRefusedError(ValueError):
    """Manifest/piano rifiutato fail-closed (mai valori segreto nel msg)."""


def _hash(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def redact(value: Any, key: str = "") -> Any:
    """Redige valori segreto-like: resta solo hash, mai l'estratto."""
    if isinstance(value, dict):
        return {k: redact(v, k) for k, v in sorted(value.items())}
    if isinstance(value, list):
        return [redact(v, key) for v in value]
    if isinstance(value, str) and (
            SECRET_KEY_RE.search(key) or SECRET_VALUE_RE.search(value)):
        return {"redacted": True, "sha256_16": _hash(value)}
    return value


def _scan_key(k: Any, v: Any, path: str) -> None:
    lk = str(k).lower()
    if lk in {"auto_deploy", "auto_apply", "auto_update"} and v:
        raise DeployRefusedError(f"auto-deploy vietato: {path}{k}")
    if lk in {"docker_socket", "socket_docker"} and v:
        raise DeployRefusedError(f"socket Docker vietato: {path}{k}")
    if SECRET_KEY_RE.search(str(k)) and isinstance(v, str) and v:
        raise DeployRefusedError(
            f"valore segreto nel manifest vietato (solo nomi env): {path}{k}")


def _scan_forbidden(obj: Any, path: str = "") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            _scan_key(k, v, path)
            _scan_forbidden(v, f"{path}{k}.")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}{i}.")
    elif isinstance(obj, str):
        if DOCKER_SOCKET_RE.search(obj):
            raise DeployRefusedError(f"socket container vietato: {path}")
        if SECRET_VALUE_RE.search(obj):
            raise DeployRefusedError(f"valore segreto-like vietato: {path}")


def _env_names(manifest: dict[str, Any]) -> list[str]:
    env_names = manifest.get("env_names", [])
    if not isinstance(env_names, list) or not all(
            isinstance(e, str) and ENV_NAME_RE.match(e) for e in env_names):
        raise DeployRefusedError("env_names: solo NOMI env maiuscoli, no valori")
    return env_names


def validate_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """Valida un manifest deploy senza segreti; ritorna copia normalizzata."""
    if not isinstance(manifest, dict):
        raise DeployRefusedError("manifest non oggetto")
    _scan_forbidden(manifest)
    if manifest.get("schema") != MANIFEST_SCHEMA:
        raise DeployRefusedError(f"schema atteso {MANIFEST_SCHEMA}")
    name = manifest.get("app")
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise DeployRefusedError("app: nome non valido")
    version = manifest.get("version")
    if not isinstance(version, str) or not version.strip():
        raise DeployRefusedError("version mancante")
    runtime = manifest.get("runtime", "systemd-user")
    if runtime not in RUNTIMES:
        raise DeployRefusedError(f"runtime non ammesso: {runtime}")
    host = manifest.get("host", "127.0.0.1")
    if host not in LOOPBACK_HOSTS:
        raise DeployRefusedError("host: solo loopback ammesso")
    port = manifest.get("port")
    if not isinstance(port, int) or not 1024 <= port <= 65535:
        raise DeployRefusedError("port: intero 1024-65535 richiesto")
    health = manifest.get("health_path", "/health")
    if not isinstance(health, str) or not health.startswith("/"):
        raise DeployRefusedError("health_path deve iniziare con /")
    env_names = _env_names(manifest)
    data_class = manifest.get("data_class", "internal")
    if data_class not in {"public", "internal"}:
        raise DeployRefusedError("data_class: secret mai in manifest deploy")
    return {
        "schema": MANIFEST_SCHEMA, "app": name, "version": version,
        "runtime": runtime, "host": host, "port": port,
        "health_path": health, "env_names": sorted(env_names),
        "data_class": data_class,
        "memory_max_mb": manifest.get("memory_max_mb"),
    }


def deploy_plan(current: dict[str, Any] | None,
                desired: dict[str, Any]) -> dict[str, Any]:
    """Diff deterministico redatto current->desired. Nessun apply."""
    des = validate_manifest(desired)
    cur = validate_manifest(current) if current else None
    changes: list[dict[str, Any]] = []
    keys = sorted(set(des) | set(cur or {}))
    for k in keys:
        old = (cur or {}).get(k)
        new = des.get(k)
        if old != new:
            changes.append({
                "field": k,
                "from": redact(old, k), "to": redact(new, k),
                "from_hash": _hash(old), "to_hash": _hash(new),
            })
    plan = {
        "schema": SCHEMA, "kind": "deploy-plan", "state": STATE,
        "app": des["app"], "changes": changes,
        "changed_fields": [c["field"] for c in changes],
        "noop": not changes,
        "apply_allowed": False, "auto_deploy": False,
        "requires_operator_gate": True,
        "steps_proposed": [
            "verifica manifest e diff redatto con operator",
            "snapshot/rollback noto prima di qualsiasi apply manuale",
            "avvio nuova versione su loopback, probe health",
            "promozione solo se health pass, altrimenti rollback gated",
        ],
        "rollback": rollback_plan(cur, des, health_ok=None),
    }
    plan["plan_hash"] = _hash({k: plan[k] for k in
                               ("app", "changes", "changed_fields")})
    return plan


def evaluate_health(probes: list[dict[str, Any]],
                    min_ok_ratio: float = 1.0,
                    max_latency_ms: float | None = None) -> dict[str, Any]:
    """Valutazione pura di probe gia' raccolte; nessuna rete qui."""
    if not probes:
        raise DeployRefusedError("nessuna probe: health ignota, fail-closed")
    if not 0 < min_ok_ratio <= 1:
        raise DeployRefusedError("min_ok_ratio fuori range")
    ok = 0
    latencies: list[float] = []
    for p in probes:
        good = bool(p.get("ok")) and int(p.get("status", 0)) in range(200, 400)
        lat = p.get("latency_ms")
        if isinstance(lat, (int, float)):
            latencies.append(float(lat))
            if max_latency_ms is not None and lat > max_latency_ms:
                good = False
        ok += int(good)
    ratio = ok / len(probes)
    return {
        "schema": SCHEMA, "kind": "health", "state": STATE,
        "probes": len(probes), "ok": ok, "ok_ratio": round(ratio, 4),
        "max_latency_ms_observed": max(latencies) if latencies else None,
        "verdict": "pass" if ratio >= min_ok_ratio else "fail",
    }


def rollback_plan(current: dict[str, Any] | None,
                  desired: dict[str, Any],
                  health_ok: bool | None) -> dict[str, Any]:
    """Rollback solo proposto e gated: mai auto-apply distruttivo."""
    return {
        "kind": "rollback-plan",
        "needed": health_ok is False,
        "to_version": (current or {}).get("version"),
        "from_version": desired.get("version"),
        "auto_apply": False, "destructive": False,
        "requires_operator_gate": True,
        "steps_proposed": [
            "ferma promozione nuova versione (nessuna cancellazione dati)",
            "ripristina unit/manifest versione precedente nota",
            "probe health su loopback della versione ripristinata",
            "registra outcome e causa, nessun retry in loop",
        ],
    }


def preview_plan(name: str, ttl_s: int, synthetic: bool = True,
                 data_class: str = "public", host: str = "127.0.0.1",
                 port: int = 0, now_epoch: int | None = None
                 ) -> dict[str, Any]:
    """Preview effimera: TTL limitato, dati sintetici, solo loopback."""
    if not NAME_RE.match(name or ""):
        raise DeployRefusedError("preview: nome non valido")
    if not isinstance(ttl_s, int) or not TTL_MIN_S <= ttl_s <= TTL_MAX_S:
        raise DeployRefusedError(
            f"preview: TTL {TTL_MIN_S}-{TTL_MAX_S}s obbligatorio")
    if synthetic is not True:
        raise DeployRefusedError("preview: dati sintetici obbligatori")
    if data_class != "public":
        raise DeployRefusedError("preview: solo dati public/sintetici")
    if host not in LOOPBACK_HOSTS:
        raise DeployRefusedError("preview: solo loopback")
    if port != 0 and not 1024 <= port <= 65535:
        raise DeployRefusedError("preview: porta effimera o 1024-65535")
    plan: dict[str, Any] = {
        "schema": SCHEMA, "kind": "preview-plan", "state": STATE,
        "name": name, "ttl_s": ttl_s, "synthetic_data": True,
        "data_class": "public", "host": host,
        "port": port or "ephemeral-loopback",
        "secrets": "esclusi", "auto_deploy": False,
        "requires_operator_gate": True,
        "cleanup": [
            "stop unit preview alla scadenza TTL",
            "rimozione stato preview sintetico dichiarato",
            "report PSS e outcome, nessun dato produzione toccato",
        ],
    }
    if now_epoch is not None:
        plan["expires_at_epoch"] = now_epoch + ttl_s
    return plan


def socket_activation_template(name: str, port: int, exec_start: str,
                               memory_max_mb: int = 256) -> dict[str, Any]:
    """Template systemd socket activation come testo: niente daemon default."""
    if not NAME_RE.match(name or ""):
        raise DeployRefusedError("socket: nome non valido")
    if not isinstance(port, int) or not 1024 <= port <= 65535:
        raise DeployRefusedError("socket: porta 1024-65535")
    if (not exec_start.startswith("/") or SHELL_META_RE.search(exec_start)
            or DOCKER_SOCKET_RE.search(exec_start)):
        raise DeployRefusedError(
            "socket: ExecStart assoluto senza shell/socket container")
    if not 32 <= memory_max_mb <= 1400:
        raise DeployRefusedError("socket: MemoryMax 32-1400 MB")
    socket_unit = (
        "[Unit]\n"
        f"Description=FangBridge {name} socket (shadow template)\n\n"
        "[Socket]\n"
        f"ListenStream=127.0.0.1:{port}\n"
        "Accept=no\n\n"
        "[Install]\nWantedBy=sockets.target\n")
    service_unit = (
        "[Unit]\n"
        f"Description=FangBridge {name} (socket-activated, shadow)\n"
        f"Requires={name}.socket\nAfter=network.target\n\n"
        "[Service]\n"
        f"ExecStart={exec_start}\n"
        "NoNewPrivileges=true\nPrivateTmp=true\nProtectSystem=strict\n"
        f"MemoryMax={memory_max_mb}M\n"
        "# idle-stop dichiarato nel servizio applicativo, non autoscaler\n")
    return {
        "schema": SCHEMA, "kind": "socket-activation-template",
        "state": STATE, "name": name, "listen": f"127.0.0.1:{port}",
        "installed": False, "enabled_by_default": False,
        "daemon_resident": False, "requires_operator_gate": True,
        "units": {f"{name}.socket": socket_unit,
                  f"{name}.service": service_unit},
        "note": "template documentale: installazione/abilitazione solo "
                "manuale gated, misura PSS idle vs avvio manuale",
    }


def pss_scenarios(samples: dict[str, dict[str, float]],
                  budget_mb: float = RAM_TOTAL_MB) -> dict[str, Any]:
    """PSS completo per scenario: panel+runtime+app(+build), no scorciatoie."""
    if not samples:
        raise DeployRefusedError("pss: nessuno scenario")
    out: dict[str, Any] = {}
    for scenario in sorted(samples):
        if scenario not in PSS_SCENARIOS:
            raise DeployRefusedError(f"pss: scenario ignoto {scenario}")
        vals = samples[scenario]
        unknown = set(vals) - set(PSS_CATEGORIES)
        if unknown:
            raise DeployRefusedError(f"pss: categorie ignote {sorted(unknown)}")
        required = {"panel", "runtime", "app"} | (
            {"build"} if scenario == "build" else set())
        missing = sorted(required - set(vals))
        total = round(sum(float(v) for v in vals.values()), 1)
        out[scenario] = {
            "categories_mb": {k: float(vals[k]) for k in sorted(vals)},
            "total_mb": total, "complete": not missing,
            "missing": missing,
            "budget_mb": budget_mb,
            "within_budget": total <= budget_mb and not missing,
            "verdict": ("incomplete-never-compare" if missing else
                        "within-budget" if total <= budget_mb
                        else "over-budget"),
        }
    return {"schema": SCHEMA, "kind": "pss-scenarios", "state": STATE,
            "scenarios": out,
            "rule": "mai confrontare solo pannello/processo principale: "
                    "totale panel+runtime+app+build, idle e carico, "
                    "hardware reale"}


def sandbox_profiles() -> dict[str, Any]:
    return {"schema": SCHEMA, "kind": "sandbox-profiles", "state": STATE,
            "profiles": SANDBOX_PROFILES,
            "docker_socket_anywhere": False,
            "secret_forward_anywhere": False}


def validate_sandbox_profile(profile: dict[str, Any]) -> dict[str, Any]:
    _scan_forbidden(profile)
    if profile.get("docker_socket") or profile.get("secret_forward"):
        raise DeployRefusedError("profilo: socket Docker/secret-forward vietati")
    if profile.get("isolation") == "microvm-local":
        raise DeployRefusedError(
            "profilo full: microVM locale non disponibile, non fingere")
    return {"ok": True, "profile": redact(profile)}


def status() -> dict[str, Any]:
    return {
        "schema": SCHEMA, "state": STATE, "installed_gocker": False,
        "docker_socket": False, "auto_deploy": False,
        "patterns": ["deploy-plan-diff-redatto", "health-rollback-gated",
                     "preview-ttl-sintetico-loopback",
                     "systemd-socket-activation-template",
                     "pss-scenari-completi", "profili-sandbox-shared-hybrid-full"],
        "gate": "apply/installazione/promozione solo gate operator + outcome",
    }


def _load_json(path: str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fang-deploy-patterns")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("profiles")
    p_plan = sub.add_parser("plan")
    p_plan.add_argument("--desired", required=True)
    p_plan.add_argument("--current")
    p_health = sub.add_parser("health")
    p_health.add_argument("--probes", required=True)
    p_health.add_argument("--max-latency-ms", type=float)
    p_prev = sub.add_parser("preview")
    p_prev.add_argument("--name", required=True)
    p_prev.add_argument("--ttl", type=int, required=True)
    p_prev.add_argument("--data-class", default="public")
    p_sock = sub.add_parser("socket-template")
    p_sock.add_argument("--name", required=True)
    p_sock.add_argument("--port", type=int, required=True)
    p_sock.add_argument("--exec", required=True, dest="exec_start")
    p_pss = sub.add_parser("pss")
    p_pss.add_argument("--samples", required=True)
    sub.add_parser("apply")  # esiste solo per rifiutare in modo esplicito
    args = parser.parse_args(argv)
    try:
        if args.cmd == "apply":
            raise DeployRefusedError(
                "apply automatico vietato: plan + gate operator, mai auto-deploy")
        if args.cmd == "status":
            result: Any = status()
        elif args.cmd == "profiles":
            result = sandbox_profiles()
        elif args.cmd == "plan":
            current = _load_json(args.current) if args.current else None
            result = deploy_plan(current, _load_json(args.desired))
        elif args.cmd == "health":
            result = evaluate_health(_load_json(args.probes),
                                     max_latency_ms=args.max_latency_ms)
        elif args.cmd == "preview":
            result = preview_plan(args.name, args.ttl,
                                  data_class=args.data_class)
        elif args.cmd == "socket-template":
            result = socket_activation_template(
                args.name, args.port, args.exec_start)
        else:
            result = pss_scenarios(_load_json(args.samples))
    except (DeployRefusedError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)},
                         ensure_ascii=False))
        return 2
    print(json.dumps({"ok": True, "result": result},
                     ensure_ascii=False, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
