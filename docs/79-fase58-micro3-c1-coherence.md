# 79 — Fase 58 micro3 C1: coerenza leggera in processo

Data: 2026-12-23. Esecutore engineering (CodeWhale). Scope micro: modulo
stdlib + script read-only + test. Nessun commit, nessun smoke/push, pinning
NON toccato, nessun wiring runtime capability.

## Cosa

- `src/fangbridge/coherence.py` — sola stdlib, tipizzato (mypy strict bundle,
  python 3.13):
  - digest sha256 deterministici: file, config (mapping), catalogo (sequenza);
  - epoch monotono persistito in JSON fuori repo
    (`~/.local/state/fangbridge/coherence-epoch.json`, XDG state dir);
  - stale check proiezione vs sorgente (digest registrato vs digest attuale);
  - decision record JSONL append-only, schema unico
    selezione/esclusione/blocco (ts, capability, verdict, reason, rule, scope,
    card_hash, policy_hash, outcome opzionale), sanitizzato — mai prompt né
    segreti.
- `scripts/fang-coherence-check` — sola lettura: riporta digest/epoch/stale
  senza scrivere nulla.
- `tests/test_fase58_coherence.py` — digest cambia, epoch bump, stale
  rilevato, record valido/sanitizzato.

## Verifica

- pytest (venv `/home/user/venvs/fangbridge`): 8 pass offline.
- ruff: All checks passed (modulo + test + script).
- mypy: Success, 0 errori (modulo).
- CLI eseguito read-only: nessuna scrittura in state dir (confermato).

## Limiti epistemici

- Coerenza in-process: epoch monotono garantito per processo (nessun lock
  cross-process), coerente con lo scope dichiarato "in processo".
- Il CLI è solo check: non scrive proiezione/epoch; il persist avviene via API
  del modulo (esercitato dai test).
- Nessun wiring runtime capability: il modulo è libreria in-process, nessun
  consumatore attivo (come da istruzione).
