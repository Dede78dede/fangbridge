"""Fase235: documento provider tenuto aggiornato dalla manutenzione daily.

Meccanismo locale, zero rete e zero token:
- fingerprint delle sorgenti che alimentano docs/234 (config, catalogo,
  passport, registro scarti): se cambiano, alert "documento da rivedere";
- scadenze dichiarate in config/provider-doc-maintenance.toml (pack,
  trial) con soglie di alert, piu' TTL passport e verified_on free-pool;
- presenza chiavi per NOME soltanto dalla fonte segreti (mai valori);
- blocco generato nel documento aggiornato solo quando cambia qualcosa
  di materiale (bucket scadenza, chiavi, stale, fingerprint), cosi' la
  manutenzione daily non sporca il repo ogni giorno;
- stato/alert deduplicati fuori repo (dir 700, file 600).

Il check non riscrive le tabelle semantiche (limiti/modelli): segnala
che vanno riviste da operator/Muse con evidenza. Nessun auto-paid, nessuna
registrazione, nessun nuovo timer: gira nella manutenzione daily 04:30.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tomllib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BEGIN = "<!-- provider-doc-maintenance:begin -->"
END = "<!-- provider-doc-maintenance:end -->"
DEFAULT_CONFIG = "config/provider-doc-maintenance.toml"
_ENV_NAME = re.compile(r"^([A-Z][A-Z0-9_]*)\s*=")


def _today(now: datetime | date | None) -> date:
    if now is None:
        return datetime.now(timezone.utc).date()
    return now.date() if isinstance(now, datetime) else now


def _parse_date(value: Any) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def load_config(root: Path, config_rel: str = DEFAULT_CONFIG) -> dict[str, Any]:
    with (root / config_rel).open("rb") as fh:
        return tomllib.load(fh)


def fingerprint(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def secret_names(path: Path) -> set[str] | None:
    """Nomi env presenti nella fonte segreti. I valori non vengono letti
    in output/stato: si estrae solo cio' che precede il primo '='."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    names = set()
    for line in lines:
        match = _ENV_NAME.match(line.strip())
        if match:
            names.add(match.group(1))
    return names


def _bucket(days_remaining: int | None, thresholds: list[int]) -> str:
    if days_remaining is None:
        return "unknown"
    if days_remaining < 0:
        return "expired"
    for threshold in sorted(thresholds):
        if days_remaining <= threshold:
            return f"<={threshold}d"
    return "ok"


def _alert(alerts: list[dict[str, Any]], alert_id: str, severity: str,
           message: str, action: str) -> None:
    alerts.append({"id": alert_id, "severity": severity,
                   "message": message, "action": action})


def collect(root: Path, cfg: dict[str, Any], today: date,
            secrets_path: Path, onboarding_state: Path | None) -> dict[str, Any]:
    alerts: list[dict[str, Any]] = []
    sources: dict[str, str | None] = {}
    for rel in cfg.get("sources", []):
        digest = fingerprint(root / rel)
        sources[rel] = digest
        if digest is None:
            _alert(alerts, f"source-missing:{rel}", "critical",
                   f"sorgente documento provider assente: {rel}",
                   "ripristinare file o aggiornare config/doc234")

    deadlines = []
    for item in cfg.get("deadlines", []):
        when = _parse_date(item.get("date"))
        days = (when - today).days if when else None
        thresholds = [int(x) for x in item.get("alert_days", [30, 14, 7, 1])]
        bucket = _bucket(days, thresholds)
        deadlines.append({**{k: item.get(k) for k in
                             ("id", "provider", "label", "action")},
                          "date": when.isoformat() if when else None,
                          "days_remaining": days, "bucket": bucket})
        if bucket == "expired":
            _alert(alerts, f"deadline-expired:{item.get('id')}", "critical",
                   f"scadenza passata: {item.get('label')} ({when})",
                   str(item.get("action", "decisione operator")))
        elif bucket != "ok":
            _alert(alerts, f"deadline-soon:{item.get('id')}:{bucket}", "warn",
                   f"scadenza {item.get('label')}: {when}, {days} giorni",
                   str(item.get("action", "pianificare uso/decisione operator")))

    # Regolo trial: stato dinamico fuori repo, mai auto-paid.
    regolo: dict[str, Any] = {"status": "unknown"}
    try:
        from fangbridge.provider_onboarding import trial_status
        regolo = trial_status("regolo", state_path=onboarding_state)
    except Exception as exc:  # stato illeggibile = alert, non crash daily
        _alert(alerts, "regolo-trial-state-error", "warn",
               f"stato trial Regolo illeggibile: {type(exc).__name__}",
               "verificare provider-onboarding state")
    if regolo.get("status") == "expired":
        _alert(alerts, "regolo-trial-expired", "critical",
               "trial Regolo scaduto", "stop eval, nessun auto-paid senza gate operator")
    elif regolo.get("status") == "alert":
        _alert(alerts, "regolo-trial-alert", "warn",
               f"trial Regolo: {regolo.get('days_remaining')} giorni rimasti",
               "usare finestra PUBLIC shadow o chiudere")
    elif regolo.get("status") == "not_started":
        _alert(alerts, "regolo-trial-not-started", "info",
               "trial Regolo non avviato (chiave assente)",
               "registrazione operator quando decide; timer parte solo con chiave")

    # Passport TTL: provider free/trial scadono in fretta, vanno riprovati.
    passport_stale: list[str] = []
    passport_soon: list[str] = []
    passport_path = root / cfg.get("passport_file", "config/capability-passports.json")
    try:
        passports = json.loads(passport_path.read_text(encoding="utf-8"))["passports"]
    except (OSError, KeyError, json.JSONDecodeError):
        passports = []
        _alert(alerts, "passport-unreadable", "critical",
               "capability-passports.json illeggibile", "ripristinare passport")
    soon_days = int(cfg.get("passport_alert_days", 3))
    for passport in passports:
        epistemic = passport.get("epistemic") or {}
        probe = _parse_date(epistemic.get("probe_date"))
        ttl = epistemic.get("ttl_days")
        if probe is None or ttl is None:
            continue
        expires = probe + timedelta(days=int(ttl))
        remaining = (expires - today).days
        if remaining < 0:
            passport_stale.append(str(passport.get("id")))
        elif remaining <= soon_days:
            passport_soon.append(str(passport.get("id")))
    if passport_stale:
        _alert(alerts, "passport-stale", "warn",
               f"passport scaduti ({len(passport_stale)}): {', '.join(passport_stale)}",
               "riprobe zero-pay/eval cached e aggiornare probe_date")
    if passport_soon:
        _alert(alerts, "passport-expiring", "info",
               f"passport in scadenza <={soon_days}d: {', '.join(passport_soon)}",
               "pianificare riprobe")

    # verified_on free-pool: limiti/modelli invecchiano, review periodica.
    verified_stale: list[str] = []
    max_age = int(cfg.get("verified_max_age_days", 45))
    try:
        with (root / cfg.get("free_pool_file", "config/free-pool.toml")).open("rb") as fh:
            providers = tomllib.load(fh).get("providers", {})
    except (OSError, tomllib.TOMLDecodeError):
        providers = {}
        _alert(alerts, "free-pool-unreadable", "critical",
               "free-pool.toml illeggibile", "ripristinare config free-pool")
    for name, provider in providers.items():
        verified = _parse_date((provider.get("quota") or {}).get("verified_on"))
        if verified is None or (today - verified).days > max_age:
            verified_stale.append(name)
    if verified_stale:
        _alert(alerts, "free-pool-verified-stale", "warn",
               f"verified_on oltre {max_age}d o assente: {', '.join(verified_stale)}",
               "riverificare limiti/modelli su fonti ufficiali e doc234")

    # Chiavi: presenza per nome, mai valori.
    names = secret_names(secrets_path)
    keys: dict[str, str] = {}
    for item in cfg.get("key_checks", []):
        env = str(item.get("env", ""))
        if names is None:
            keys[env] = "unknown"
        else:
            keys[env] = "present" if env in names else "missing"
        if keys[env] == "missing" and item.get("alert_if_missing"):
            _alert(alerts, f"key-missing:{env}", "info",
                   f"{item.get('provider')}: chiave {env} assente",
                   str(item.get("action", "registrazione operator, chiave file600")))
        if keys[env] == "unknown":
            _alert(alerts, f"key-unknown:{env}", "warn",
                   f"fonte segreti illeggibile per {env} (solo nomi)",
                   "verificare permessi fonte segreti")
    for item in cfg.get("unknowns", []):
        _alert(alerts, f"unknown:{item.get('id')}", "info",
               str(item.get("label", item.get("id"))),
               str(item.get("action", "verifica operator/console")))

    return {"sources": sources, "deadlines": deadlines, "regolo_trial": regolo,
            "passport_stale": passport_stale, "passport_soon": passport_soon,
            "verified_stale": verified_stale, "keys": keys, "alerts": alerts}


def render_block(result: dict[str, Any]) -> str:
    lines = [BEGIN,
             "## Stato manutenzione documento (generato, Fase235)",
             "",
             "Aggiornato dalla manutenzione daily solo quando cambia qualcosa",
             "di materiale. Alert completi nello stato fuori repo e nel log",
             "manutenzione; tabelle sopra riviste con evidenza, mai auto-paid.",
             "",
             "| Voce | Stato |",
             "|---|---|"]
    for deadline in result["deadlines"]:
        lines.append(f"| Scadenza {deadline['label']} | {deadline['date']} "
                     f"({deadline['bucket']}) |")
    regolo = result["regolo_trial"]
    lines.append(f"| Trial Regolo | {regolo.get('status')} |")
    for env, status in sorted(result["keys"].items()):
        lines.append(f"| Chiave {env} (solo nome) | {status} |")
    lines.append(f"| Passport scaduti | {len(result['passport_stale'])} |")
    lines.append(f"| Passport in scadenza | {len(result['passport_soon'])} |")
    lines.append(f"| verified_on da rivedere | {len(result['verified_stale'])} |")
    digest = hashlib.sha256(json.dumps(
        result["sources"], sort_keys=True).encode()).hexdigest()[:12]
    lines.append(f"| Fingerprint sorgenti | {digest} |")
    active = sorted({a["id"] for a in result["alerts"]})
    lines.append(f"| Alert attivi | {', '.join(active) if active else 'nessuno'} |")
    lines.append(END)
    return "\n".join(lines) + "\n"


def apply_block(doc_path: Path, block: str) -> bool:
    """Scrive il blocco solo se diverso. Ritorna True se doc cambiato."""
    try:
        text = doc_path.read_text(encoding="utf-8")
    except OSError:
        text = ""
    if BEGIN in text and END in text:
        start = text.index(BEGIN)
        stop = text.index(END) + len(END)
        new = text[:start] + block.rstrip("\n") + text[stop:]
    else:
        new = text.rstrip("\n") + "\n\n" + block
    if new == text:
        return False
    tmp = doc_path.with_suffix(doc_path.suffix + ".tmp")
    tmp.write_text(new, encoding="utf-8")
    os.replace(tmp, doc_path)
    return True


def _load_state(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def check(*, root: Path | str | None = None, apply: bool = False,
          now: datetime | date | None = None,
          state_path: Path | str | None = None,
          secrets_path: Path | str | None = None,
          onboarding_state: Path | str | None = None,
          config_rel: str = DEFAULT_CONFIG) -> dict[str, Any]:
    root_path = Path(root).expanduser() if root else Path(__file__).resolve().parents[2]
    cfg = load_config(root_path, config_rel)
    today = _today(now)
    state_file = (Path(state_path).expanduser() if state_path else
                  Path(cfg.get("state_path",
                               "~/.local/state/fangbridge/provider-doc-maintenance.json")
                       ).expanduser())
    secrets_file = (Path(secrets_path).expanduser() if secrets_path else
                    Path(cfg.get("secrets_path",
                                 "~/.config/fangbridge/secrets.env")).expanduser())
    onboarding_file = (Path(onboarding_state).expanduser() if onboarding_state
                       else None)
    result = collect(root_path, cfg, today, secrets_file, onboarding_file)

    previous = _load_state(state_file)
    previous_sources = previous.get("sources") or {}
    changed_sources = sorted(
        rel for rel, digest in result["sources"].items()
        if previous_sources.get(rel) not in (None, digest))
    first_run = not previous_sources
    if changed_sources:
        _alert(result["alerts"], "doc-sources-changed", "warn",
               f"sorgenti cambiate dall'ultimo check: {', '.join(changed_sources)}",
               "rivedere tabelle doc234 (limiti/modelli/stati) e committare")

    cooldown = int(cfg.get("alert_cooldown_days", 7))
    seen: dict[str, Any] = dict(previous.get("alerts_seen") or {})
    new_alerts, repeated = [], []
    for alert in result["alerts"]:
        last = _parse_date((seen.get(alert["id"]) or {}).get("last"))
        if last is None or (today - last).days >= cooldown \
                or alert["severity"] == "critical":
            new_alerts.append(alert)
        else:
            repeated.append(alert["id"])
        entry = seen.setdefault(alert["id"], {"first": today.isoformat()})
        entry["last"] = today.isoformat()
        entry["severity"] = alert["severity"]

    doc_rel = cfg.get("document", "docs/234-provider-free-token-tabella-completa.md")
    block = render_block(result)
    doc_updated = apply_block(root_path / doc_rel, block) if apply else False

    state = {"schema": "fangbridge.provider-doc-maintenance/1",
             "last_check": today.isoformat(), "sources": result["sources"],
             "alerts_seen": seen,
             "active_alert_ids": sorted({a["id"] for a in result["alerts"]}),
             "deadlines": result["deadlines"], "keys": result["keys"],
             "passport_stale": result["passport_stale"],
             "verified_stale": result["verified_stale"]}
    _save_state(state_file, state)
    return {"status": "ok", "date": today.isoformat(), "first_run": first_run,
            "document": doc_rel, "doc_updated": doc_updated,
            "changed_sources": changed_sources,
            "deadlines": result["deadlines"], "regolo_trial": result["regolo_trial"],
            "keys": result["keys"],
            "passport_stale": result["passport_stale"],
            "passport_soon": result["passport_soon"],
            "verified_stale": result["verified_stale"],
            "alerts_new": new_alerts, "alerts_repeated": repeated,
            "alerts_active": result["alerts"],
            "critical": sum(1 for a in result["alerts"]
                            if a["severity"] == "critical"),
            "state_path": str(state_file)}
