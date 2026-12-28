# 76 — Fase 56 sandbox/monitoring

Aggiornato: 2026-12-22. Micro docs: sola analisi/documentazione, nessun commit,
nessuna registrazione, nessuna installazione.

## Oggetto

Decisione su sandbox e monitoring per `~/.deepseek` su local-host. Scope micro:
solo analisi e documentazione. Nessuna registrazione account/key, nessuna
installazione, nessun wiring runtime, nessun commit.

## Sandbox

- **Primario: Bubblewrap** (`scripts/fang-sandbox`, stdlib, fail-closed).
  Presente e funzionante su local-host: `bwrap 0.11.1` in `/usr/bin/bwrap`,
  `kernel.unprivileged_userns_clone=1` (Fase 34, docs/54). Resta il sandbox
  primario finché sufficiente: rete OFF (`--unshare-all`), home invisibile,
  env ripulita (`--clearenv`), bind sensibili rifiutati, capability droppate,
  fail-closed senza bwrap (exit 127, mai eseguito fuori sandbox).
- **Remoto Daytona: NON adottato/registrato.** Assente su local-host (`daytona`
  non in PATH), nessuna registrazione account. Entra solo con evidenza che
  Bubblewrap è insufficiente (isolamento kernel non bastante, ambienti remoti
  usa-e-getta, multi-tenant non coperti dal wrapper locale) → registrazione/
  spesa gate operator.

## Monitoring

- **Grafana/Sentry: NON adottati/registrati.** Assenti su local-host
  (`grafana-server`, `sentry-cli` non in PATH), nessuna registrazione
  account. Solo preparazione sanitizzata EU: nessun segreto, nessun prompt
  nei log. Baseline attuale: export JSONL locale schema GenAI
  off-by-default (ADR 0012), nessun consumer remoto. Grafana/Sentry entrano
  solo con consumatore concreto e dopo gate operator.
- **Invarianti sanitizzazione**: mai segreti, mai prompt/testi richiesta nei
  log o export; audit per nome, mai per valore (come Fase 54).

## Gate (registrazioni/spese)

- Nessuna registrazione account/key eseguita in questa fase. Qualunque
  registrazione (Daytona, Grafana Cloud, Sentry) resta gate operator: free dove
  possibile, no carta, EU/Italia verificati, audit per nome, nessun
  segreto/prompt nei log.

## Stato

- Docs fatti (`docs/76-fase56-sandbox-monitoring.md`), registro scarti
  aggiornato (REGISTRO-SCARTI.md, registro88). Commit pendente, nessun push.
