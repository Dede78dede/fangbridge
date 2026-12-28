# 218 — Piano212 Fase2 perimetro mcp-servers + audit negativi

Data 2026-12-28. Prima finestra Fase2: governance proporzionata al
rischio, nessun modulo sistema diventa live/default.

## Mappa rischio 202/202 tracciati Git (2 moduli locali gitignored *secret* fuori mappa/repo) moduli

`scripts/fang-mcp-risk-map generate|check [--ruff]` +
`config/mcp-risk-map.json`: segnali AST/testo dichiarati
(subprocess/shell=True/sudo/os.system/import rete/scritture fs/nomi
env segreti solo nomi), stato catalogo MCP risolto, data-class max
conservativa, privilegi, gate per modulo.

| Rischio | Moduli |
|---|---:|
| system (apt/ssh/dbus/android/chrome/credentials/autonomous/hands/sudo/os) | 27 |
| network | 47 |
| write_local | 66 |
| read_only | 61 |
| helper | 1 |

Moduli con shell=True: 37; con sudo: 9. Mappa = governance, non
autorizzazione: system richiede operator esplicito + profilo/restart.

## Ruff critico ratchet

E722 bare-except 204 + S602 shell=True 123 = 327 finding mcp-servers
(ruff 0.17.8 su local-host). Baseline in mappa, `check --ruff` in CI:
conteggi possono solo scendere, mai salire. Fix di massa non fatto:
123 shell=True vanno revisionati per modulo sistema prima (finestre
successive), non sed cieco che rompe tool funzionanti.

## Audit negativi (test_fase218)

- Executor: id inventato deny, blocked serena deny, provider free
  deny INTERNAL e SECRET, ALLOWLIST argv liste stringhe,
  PROTECTED_POLICY_PATHS presente.
- Lane allocator/meta-router: INTERNAL mai free_public/provider,
  SECRET blocked_secret, critical zero-pay nessun pay silenzioso.
- Passport egress: SECRET deny ogni destinazione remota, INTERNAL
  deny provider free.
Finding aperti dichiarati: shell=True/sudo nei moduli sistema
restano rischio dominante finche revisionati; mypy/coverage solo
moduli sistema = finestra successiva, scelta operator su priorita
(revisione shell moduli system vs mypy system vs chiusura cella
INTERNAL doc216).
Rollback: rimuovi step CI ratchet e mappa; nessun runtime cambiato.
