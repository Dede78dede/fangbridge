# Fase222 — Piano219 Fase A: footprint PSS scenari + safe-mode read-only

Data: 2026-12-28. Misure su local-host, zero rete, zero spesa.

## Implementato

- `src/fangbridge/footprint_safe.py`: PSS da `smaps_rollup` (non somma RSS),
  confini espliciti `fangbridge_resident` / `codewhale_core` / `on_demand` /
  `desktop_other`, MemAvailable/swap/PSI nello stesso record.
- `scripts/fang-footprint snapshot|scenarios|safe-plan|safe-drill|baseline`.
- Safe mode read-only: capability list/search/status `--no-cache`, lane
  plan/status senza `--record`, ledger summary, footprint. Disabilitati nel
  percorso recupero: executor, provider free/web, meta-router MCP, hook non
  essenziali, promozioni. Invarianti non disattivati: SECRET mai
  web/free/modello, INTERNAL mai free/web, gate operator push/spesa.
- `config/baseline-host.json`: baseline misurata, budget **proposto non
  bloccante** finché operator non lo approva (scelta piano219: misura prima).

## Misure reali local-host 2026-12-28 sera

| Scenario | Esito | Tempo |
|---|---|---:|
| Idle snapshot | residente FangBridge ~3,2–4,2 MiB PSS (idle_detector), Engram ~0,1 MiB, desktop/Chrome ~902–908 MiB | — |
| Atlas search cache | exit 0 | ~506 ms CLI |
| Atlas search no-cache | exit 0 | ~1467 ms CLI |
| Lane plan INTERNAL | exit 0 | ~436 ms |
| Lane plan PUBLIC | exit 0 | ~443 ms |
| Safe-mode drill 5 step | exit 0 tutti | **4,575 s ≤ 60 s** |

MemAvailable ~1,53 GiB, PSI memory avg10 0,00 al momento misura.
CodeWhale TUI non attivo durante misura: confine `codewhale_core` completo
(TUI+core MCP) resta da misurare in sessione reale operator; non dichiarato.

## Lettura onesta

- Il residente FangBridge misurato è ordini di grandezza sotto il target
  Qwen 150 MiB; il dominatore RAM è desktop/Chrome (~0,9 GiB PSS), non il
  layer. Budget residente 150 MiB è quindi adottabile come gate osservabile
  senza rischio, ma diventa bloccante solo con approvazione operator.
- CLI Python import ~0,4 s/step domina il drill; MTTR safe-mode dimostrato
  4,6 s, non stimato.
- Confine euristico da cmdline: dichiarato, non prova di proprietà processo.

## Rollback

Rimuovi `scripts/fang-footprint` + modulo; nessun default cambiato,
safe mode è percorso aggiuntivo read-only, core-lite invariato.
