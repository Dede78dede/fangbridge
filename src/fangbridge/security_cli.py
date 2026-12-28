"""Fase78 — Wrapper opt-in Semgrep locale / SafeDep vet public.

Nessun core/default/daemon: due CLI occasionali, processo effimero,
timeout duro, env ripulita dai segreti. Semgrep: solo regole locali
proprie (config/semgrep-rules.yml), metrics/version-check off,
--jobs 1, SARIF locale, mai config registry. SafeDep vet: solo
--malware-query su manifest PUBLIC sintetici/pubblici, mai chiave,
cloud o manifest del repo (INTERNAL). Binari isolati fuori repo con
pin versione+hash in config/p1-pins.json; nessun auto-install.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
P1_BASE = Path.home() / ".local/share/fangbridge/p1"
SEMGREP_BIN = P1_BASE / "semgrep-venv/bin/semgrep"
SAFEDEP_BIN = P1_BASE / "safedep-vet/v1.20.0/vet"
SEMGREP_RULES = ROOT / "config/semgrep-rules.yml"

SECRET_NAME = re.compile(
    r"(^\.env($|\.)|secrets?\.env$|\.pem$|\.key$|id_rsa|credentials|"
    r"firebase-service-account)", re.I)
# Env mai passata ai tool esterni: chiavi/token di qualsiasi provider.
SECRET_ENV = re.compile(
    r"(API[_-]?KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|AUTH)", re.I)


class GuardError(ValueError):
    """Violazione data-class / percorso: fail-closed, exit 2."""


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if not SECRET_ENV.search(k)}
    env["DO_NOT_TRACK"] = "1"
    if extra:
        env.update(extra)
    return env


def _check_target(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    if not resolved.exists():
        raise GuardError(f"target assente: {path}")
    if SECRET_NAME.search(resolved.name):
        raise GuardError(f"target con nome segreto rifiutato: {path}")
    return resolved


def semgrep_command(targets: list[Path], output: Path | None,
                    data_class: str, binary: Path | None = None,
                    ) -> tuple[list[str], dict[str, str]]:
    """Comando Semgrep locale; data_class secret sempre rifiutata."""
    if data_class not in ("public", "internal"):
        raise GuardError(
            f"data-class {data_class!r} rifiutata per Semgrep locale "
            "(ammesse: public, internal; secret mai)")
    if not targets:
        raise GuardError("nessun target")
    checked = [_check_target(t) for t in targets]
    bin_path = binary or Path(os.environ.get(
        "FANG_SEMGREP_BIN", str(SEMGREP_BIN)))
    cmd = [str(bin_path), "scan",
           "--config", str(SEMGREP_RULES),
           "--metrics=off", "--disable-version-check",
           "--jobs", "1", "--sarif", "--quiet"]
    if output is not None:
        cmd += ["--output", str(output)]
    cmd += [str(t) for t in checked]
    env = clean_env({"SEMGREP_SEND_METRICS": "off",
                     "SEMGREP_ENABLE_VERSION_CHECK": "0",
                     "SEMGREP_SETTINGS_FILE":
                     str(P1_BASE / "semgrep-settings.yml")})
    return cmd, env


def safedep_command(target: Path, output: Path | None,
                    data_class: str, binary: Path | None = None,
                    repo_root: Path | None = None,
                    ) -> tuple[list[str], dict[str, str]]:
    """Comando SafeDep vet query public; INTERNAL/SECRET rifiutate.

    Il manifest FangBridge rivela lo stack interno (INTERNAL, doc98):
    target dentro il repo rifiutati anche se dichiarati public.
    """
    if data_class != "public":
        raise GuardError(
            f"data-class {data_class!r} rifiutata per SafeDep vet "
            "(ammessa solo public: nomi/versioni vanno a servizi "
            "esterni SafeDep/OSV)")
    checked = _check_target(target)
    root = (repo_root or ROOT).resolve()
    if checked == root or root in checked.parents:
        raise GuardError(
            "target dentro il repo FangBridge rifiutato: manifest "
            "interno = INTERNAL (doc98), usare lockfile sintetico/"
            "public fuori repo")
    bin_path = binary or Path(os.environ.get(
        "FANG_SAFEDEP_BIN", str(SAFEDEP_BIN)))
    scan_dir = checked if checked.is_dir() else checked.parent
    # vet 1.20: senza enrich malware-query scansiona 0 pacchetti
    # (verificato Fase78); enrich=true e' la query Community senza
    # chiave verso api.safedep.io. insights-v2/code-evidence off.
    cmd = [str(bin_path), "--no-banner", "scan", "-D", str(scan_dir),
           "--malware-query", "--enrich=true",
           "--insights-v2=false",
           "--code-dependency-usage-evidence=false",
           "--concurrency", "1", "--silent",
           "--report-summary=false"]
    if output is not None:
        cmd += ["--report-sarif", str(output)]
    env = clean_env({"HOME": str(P1_BASE / "home"),
                     "XDG_CONFIG_HOME": str(P1_BASE / "home/.config"),
                     "XDG_CACHE_HOME": str(P1_BASE / "home/.cache")})
    return cmd, env


def run_guarded(cmd: list[str], env: dict[str, str],
                timeout: int) -> dict[str, Any]:
    """Esegue con timeout duro; binario assente = blocked, no install."""
    if timeout <= 0:
        raise GuardError("timeout deve essere > 0")
    if not Path(cmd[0]).exists():
        return {"status": "blocked_not_installed", "binary": cmd[0],
                "exit_code": 3,
                "detail": "binario isolato assente; nessun "
                          "auto-install (pin in config/p1-pins.json)"}
    home = Path(env.get("HOME", ""))
    if str(home).startswith(str(P1_BASE)):
        home.mkdir(parents=True, exist_ok=True)
    try:
        # cwd neutra: vet fa stat(".") e panica se cwd non leggibile.
        proc = subprocess.run(cmd, env=env, timeout=timeout, cwd="/tmp",
                              capture_output=True, text=True,
                              check=False)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "binary": cmd[0],
                "exit_code": 124, "timeout_seconds": timeout}
    return {"status": "ok" if proc.returncode == 0 else "tool_exit",
            "binary": cmd[0], "exit_code": proc.returncode,
            "stdout": proc.stdout, "stderr": proc.stderr}
