"""Fase149 — DSH (DeepSeek Harness) capability lazy shadow/opt-in L3.

Governance deterministica prima di qualunque dispatch:
- solo dati PUBLIC (INTERNAL/SECRET negati finche' costi/permessi DSH
  non sono dimostrati dentro budget/outcome FangBridge);
- admission RAM via ram_manager (one-shot, mai residente/default);
- cap timeout/output/costo stimato da config/dsh-shadow.toml;
- segreti: solo le variabili nominate in config passano al processo
  figlio, lette dalla fonte unica 600, mai stampate/loggate;
- outcome privacy-safe nel ledger Fase92 (route dsh_shadow, solo hash
  task/token noti/latenza/qualita'; usage DSH non riportato = UNKNOWN
  dichiarato, mai inventato).
Vietati in questa fase: external-consent credenziali, install-bundle/
pnpm, plugin import, bridge community, serve --acp, full-access.
Promozione live: outcome A/B sufficienti, zero critici, gate operator.
"""
from __future__ import annotations

import os
import resource
import subprocess
import time
import tomllib
from pathlib import Path
from typing import Any

from fangbridge.outcome_ab import OutcomeLedger
from fangbridge.paths import fangbridge_root
from fangbridge.ram_manager import admit_ram

ROOT = fangbridge_root()
CONFIG = ROOT / "config" / "dsh-shadow.toml"
SECRETS = Path.home() / ".config" / "fangbridge" / "secrets.env"
FORBIDDEN = {"external-consent", "install-bundle", "plugin-import",
             "bridge-community", "serve-acp", "full-access"}


def load_config(path: Path = CONFIG) -> dict[str, Any]:
    cfg = tomllib.loads(path.read_text(encoding="utf-8"))["dsh_shadow"]
    return dict(cfg)


def admission(data_class: str, *, action: str = "launch-headless",
              est_cost_usd: float = 0.0,
              cfg: dict[str, Any] | None = None,
              snap: dict[str, Any] | None = None) -> dict[str, Any]:
    """Decisione deterministica; deny con motivi, mai dispatch implicito."""
    cfg = cfg or load_config()
    reasons: list[str] = []
    if action in FORBIDDEN or action in cfg.get("forbidden", []):
        reasons.append(f"azione vietata Fase149: {action}")
    if data_class not in cfg.get("data_classes", ["public"]):
        reasons.append(
            f"data_class {data_class} negata: DSH shadow solo "
            f"{cfg.get('data_classes')} finche' governance non dimostrata")
    if est_cost_usd > float(cfg.get("max_est_cost_usd", 0.02)):
        reasons.append(
            f"costo stimato {est_cost_usd} > cap {cfg['max_est_cost_usd']} USD")
    ram = admit_ram(int(cfg.get("ram_reservation_mb", 350)), snap=snap)
    if ram["decision"] != "admit":
        reasons.extend(ram["reasons"])
    return {"decision": "deny" if reasons else "admit",
            "reasons": reasons or ["PUBLIC, entro cap costo/RAM, shadow L3"],
            "state": cfg.get("state"), "level": cfg.get("level"),
            "model": cfg.get("model"), "profile": cfg.get("profile"),
            "ram": ram, "promotion": cfg.get("promotion"),
            "rollback": cfg.get("rollback")}


def _named_secrets(names: list[str]) -> dict[str, str]:
    """Solo variabili nominate dalla fonte unica; valori mai loggati."""
    out: dict[str, str] = {}
    if not names or not SECRETS.is_file():
        return out
    for line in SECRETS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        if key.strip() in names:
            out[key.strip()] = val.strip().strip('"').strip("'")
    return out


def run_headless(task: str, *, data_class: str = "public",
                 est_cost_usd: float = 0.005,
                 record_outcome: bool = True,
                 ledger_path: Path | str | None = None) -> dict[str, Any]:
    """E1: launcher ufficiale headless, bounded, misurato, outcome.

    Richiede overlay gia' connesso (connect = gate operator, rollback
    `integrations dsh remove`). Il processo figlio riceve solo le
    variabili segrete nominate; output troncato; timeout con reap.
    Usage token DSH non esposto dal launcher: dichiarato UNKNOWN.
    """
    cfg = load_config()
    adm = admission(data_class, est_cost_usd=est_cost_usd, cfg=cfg)
    if adm["decision"] != "admit":
        return {"ok": False, "admission": adm, "outcome": "blocked_gate"}
    cwd = Path(str(cfg["sandbox_cwd"]))
    cwd.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items()
           if not any(s in k for s in ("KEY", "TOKEN", "SECRET",
                                       "PASSWORD", "AUTH", "CREDENTIAL"))}
    env.update(_named_secrets(list(cfg.get("secret_vars", []))))
    env["PATH"] = (str(Path.home() / ".local/bin") + ":" +
                   str(Path.home() / "bin") + ":/usr/local/bin:/usr/bin:/bin")
    cmd = ["codewhale", "--model", str(cfg["model"]), "integrations",
           "dsh", "launch", "--profile", str(cfg["profile"]), task]
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=cwd, env=env, capture_output=True, text=True,
            timeout=int(cfg["timeout_s"]), check=False)
        exit_code: int | None = proc.returncode
        out = (proc.stdout or "") + (proc.stderr or "")
        outcome = "ok" if exit_code == 0 else "fail"
    except subprocess.TimeoutExpired as exc:
        exit_code = None
        out = ((exc.stdout or b"").decode(errors="replace")
               if isinstance(exc.stdout, bytes) else (exc.stdout or ""))
        outcome = "outcome_unknown"
    elapsed = time.monotonic() - start
    rss_mb = round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
                   / 1024, 1)
    result: dict[str, Any] = {
        "ok": outcome == "ok", "outcome": outcome, "exit_code": exit_code,
        "elapsed_s": round(elapsed, 2), "child_maxrss_mb": rss_mb,
        "output": out[: int(cfg["max_output_chars"])],
        "output_truncated": len(out) > int(cfg["max_output_chars"]),
        "usage_tokens": "UNKNOWN (launcher DSH non espone usage)",
        "admission": adm}
    if record_outcome:
        ledger = OutcomeLedger(ledger_path) if ledger_path else OutcomeLedger()
        try:
            result["outcome_id"] = ledger.record(
                task=task, route="dsh_shadow", outcome=outcome,
                experiment="dsh-shadow-e1", variant="treatment",
                provider="dsh", model=str(cfg["model"]),
                data_class=data_class, latency_ms=elapsed * 1000,
                verifier="fase149-e1 usage_unknown", source="dsh-shadow")
        finally:
            ledger.close()
    return result
