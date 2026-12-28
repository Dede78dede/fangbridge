# 132 — Fase94 standalone, TUI budget, launcher/sandbox/quota

Data 2026-12-25.

## DONE dimostrato

- Hook TUI budget: alert ledger, checkpoint automatico dinamico a
  70/90/100% cap sessione, warn 70, warn forte 90, stop-istruzione 100,
  peak/ban warning. Fail-open bounded, nessun prompt/segreto.
- Limite onesto: TUI interattiva resta soft perche CodeWhale non espone
  deny/stop hook provato; hard cap reale solo wrapper headless che
  controlla processo e ferma a usage osservato. operator legge alert e
  decide sessione fresca/gate.
- Launcher/dashboard contract loopback read-only, profili
  controllato/libero/osservazione, nessun secondo stato/LAN/token URL.
- Sandbox profili + quota planner: internal mai free, retry max1,
  paid_fallback=false, reservation/commit/release gateway.
- Standalone senza Muse: discover/skill/budget/Engram/launcher locali;
  Muse certificatore opzionale, guardrail configurabili operator.

## BLOCKED / verifica con operator

Uso reale icona/frontend reconnect/approvazioni/stop gia confermato
funzionante doc128; misure RAM/CPU live con operator presente restano
verifica umana, non bloccano codice. Dashboard HTMX nuova scartata finche
contract read-only basta: secondo stato/daemon non giustificato 3,3GB.

Rollback: revert commit; hook torna checkpoint solo 100%.
