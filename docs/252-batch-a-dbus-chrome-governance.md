# Fase252 — Batch A dbus/chrome/governance

Data: 2026-12-29. Autorizzazione operator: Batch A moduli system
residui. Nessun modulo diventa live/default; core-lite invariato.

## Hardening

- `claw_dbus.py`: zero shell; solo session bus; interfaccia,
  destinazione, object path e member validati con regole nomi D-Bus;
  durata clamp 1-30s; argomenti `dbus-send` solo lista tipizzata
  `type:value` (la stringa libera storica e rifiutata).
- `fangbridge_dbus_bridge.py`: zero shell; `busctl`/`gdbus` argv;
  session bus di default, system bus solo con `bus="system"`
  esplicito; argomenti tipizzati signature+valori scalari; set
  property richiede signature; il campo `command` non e piu
  restituito.
- `fangbridge_chrome_manager.py`: zero shell, niente `pkill` per
  pattern e niente scraping URL dalla memoria di Chrome; stato da
  `/proc`, segnali solo a pid propri con comm esatto
  chrome/chromium; RAM da `/proc/meminfo`; ordine auto corretto
  kill<400MB, stop<800MB, restart>1500MB. `save_tabs` resta nello
  schema ma riporta `tabs_saved=false`: restore via
  `--restore-last-session` di Chrome.

## Governance

- `catalog_status`: chiavi catalogo hyphenated (`claw-dbus`) e stem
  modulo underscored (`claw_dbus`) normalizzati entrambi; null
  188/202 -> 85/202 (i restanti non sono nel catalogo MCP).
- Ratchet fail-closed: ruff/mypy con exit anomalo, output non JSON o
  mypy rotto fanno fallire il check; mai conteggio zero vacuo.
- Check confronta anche segnali/privilegi e baseline script/config:
  drift o ratchet alzato a mano = problema visibile.

## Conteggi prima/dopo

| Misura | Prima | Dopo |
|---|---:|---:|
| Moduli shell_true | 33 | 30 |
| Ruff S602 globale | 109 (baseline 111) | 95 |
| Ruff S602 system | 53 (baseline 55) | 39 |
| Ruff E722 globale/system | 181/41 | 181/41 |
| Mypy system errori/file | 200/16 (baseline 244/16) | 200/16 |
| catalog_status null | 188/202 | 85/202 |
| Test manifest/in CI | 378/157 | 379/158 |

Baseline abbassate ai valori misurati: ratchet scende solo.
Test negativi injection in
`tests/test_fase252_batch_a_dbus_chrome_governance.py` (gate+coverage
CI). Residui Batch B diag/os, C android, D sentinel/code_agent.
