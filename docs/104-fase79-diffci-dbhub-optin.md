# 104 — Fase79 DiffCI blocked / DBHub snapshot opt-in

Data: 2026-12-24. Opt-in personale semplice, fuori
core/default/daemon/CodeWhale, nessun push, pinning esclusa.
Pin in `config/p1-pins.json`; stato in
`config/p1-gate-registry.json` + `config/component-state.json`
(`dbhub-snapshot` opt_in, `diffci-observe` **blocked**).

## Pin, integrita', licenze (audit 2026-12-24, Node v24.24.0)

| Tool | Versione | Integrity (sha512) | Licenza | Install |
|---|---|---|---|---|
| DiffCI `@diffci.com/diffci` | 0.3.105 | `sha512-dOg3Du9H/QjcTb3ABGJUabWI831pkcyT9TpV6cLXN1oeea3Puf5TS+FvBHfclu0LjcKe031dDj7BiyOGlmzvnQ==` | MIT, Node >=22.5 | prefix isolato `~/.local/share/fangbridge/p1/diffci-0.3.105` (45 MB), `--ignore-scripts --save-exact` |
| DBHub `@bytebase/dbhub` | 2.6.0 | `sha512-VwPohs2ElwmVzCsvoeHbPS62m1sFW4AIz7ktGu1vDsE6mprhhkIch8kzUp9u88R/ciG4u5QM6OzkvpcXNfEu/A==` | MIT, Node >=22.5 | prefix isolato `~/.local/share/fangbridge/p1/dbhub-2.6.0` (175 MB), `--ignore-scripts --save-exact` |

- `npm audit`: 0 vulnerabilita' entrambi. `npm audit signatures`:
  DiffCI 22/22 firme verificate, 13 attestations; DBHub 161/161
  firme, 39 attestations. Lockfile nei prefix isolati (fuori repo).
- DiffCI bundle include `@diffci.com/core` da git pinnato
  `6f3fa38ff7b5b3a239dbe211bc7f626cd49d1264` (bundleDependencies):
  provenance piu' debole di un tarball registry puro, registrato.
- DBHub transitivo pesante: 241 pacchetti nel lock (AWS/Azure/
  DuckDB/Mongo ecc. per altri engine): costo disco/RSS registrato,
  nessun engine oltre SQLite usato dal wrapper.

## DiffCI: BLOCKED, wrapper disabilitato

- Research: telemetria/usage-count di default (repo name), update
  check giornaliero; spenti da `DO_NOT_TRACK=1` +
  `DIFFCI_NO_SEND=1` + `DIFFCI_SHARE_USAGE=0`, `--no-send` ferma
  solo upload report. MCP 9 tool schema ~1401 token (research):
  **non registrato**, nessun MCP di default. `init` scrive file
  agent nel repo, `check`/`verify` eseguono test: vietati.
- Wrapper `scripts/fang-diffci-observe observe|select|explain`
  (modulo `src/fangbridge/diffci_dbhub.py`): allowlist stretta,
  `select` = `plan` advisory (non esegue test), `explain <test>
  --json`, env telemetria off + HOME isolata, nessun passthrough,
  rev validate. Guard unit-tested (5 test Fase79).
- **Gate non passato**: backtest >=30 commit con failure-recall,
  tempo/RSS/egress **non eseguito** in Fase79: l'esecuzione del
  pacchetto scaricato ha attivato un execution-risk check e serve
  conferma esplicita di operator per eseguirlo. Quindi verdetto
  **blocked/osserva**, wrapper disabilitato di default
  (`blocked_not_enabled`, exit 3; opt-in personale
  `FANG_DIFFCI_ENABLE=1` a rischio/decision di operator, gate
  backtest resta da fare prima di dichiararlo opt_in).
  Failure-recall/tempo/RSS/egress: **sconosciuti**, non inventati.

## DBHub: opt-in snapshot stdio

- Wrapper `scripts/fang-dbhub-snapshot --db X --data-class
  internal|public` (secret rifiutata): snapshot SQLite coerente
  via backup API, copia **0444**, DSN `mode=ro`, dir temporanea
  0555, config generata (`execute_sql` readonly=true
  max_rows=100, `search_objects`, custom fisso `fang_tables`),
  solo `--transport stdio`, mai HTTP/DSN libero/DB originale.
- Proxy MCP nel wrapper: filtra `tools/list` e rifiuta
  `tools/call` fuori allowlist (execute_sql/search_objects/
  fang_tables), timeout duro per call con kill del child.
  Nota: `query_timeout` DBHub e' ignorato su SQLite nel dist
  2.6.0 (verificato staticamente): il timeout e' del proxy.
  `readonly` DBHub e' guardrail (advisory/bypass storici sul
  classificatore): il boundary e' snapshot 0444 + mode=ro.
- Eval sintetica su local-host (DB 250 righe + canary fuori snapshot,
  dettaglio `evals/fase79-diffci-dbhub.json`): tools esposti 3,
  schema 2000 char (~500 token stimati), SELECT cappata a
  max_rows=100 (0,028 s), custom/search ok, bypass
  INSERT/UPDATE/DELETE/DROP/PRAGMA write/PRAGMA query_only=off/
  ATTACH/ATTACH+SELECT/multi-statement/CTE-insert/REPLACE/
  VACUUM INTO **12/12 bloccati** (READONLY_VIOLATION), canary
  non letta, file VACUUM non creato, sorgente invariata
  (250 righe, max id 249), proxy allowlist blocca tool extra,
  RSS child ~139,7 MB, totale sessione ~3,0 s.
- Limite dichiarato: eval su copia sintetica SQLite soltanto;
  nessun altro engine, nessun DB reale, nessuna rete in uscita
  richiesta dal wrapper (stdio locale).

## Uso e gate aperti

```bash
scripts/fang-dbhub-snapshot --db /path/copia.db --data-class internal
# DiffCI: disabilitato finche' gate backtest non passa (doc104)
scripts/fang-p1-audit && scripts/fang-cohesion-check
```

Aperti (operator): conferma esecuzione DiffCI + backtest
>=30 commit failure-recall/egress prima di opt_in; push privato;
aggiornamenti versione solo con re-audit pin+integrity+licenza;
pulizia prefix p1 se spazio serve (rollback: rimuovere
`~/.local/share/fangbridge/p1/{diffci-0.3.105,dbhub-2.6.0}` e
revert commit Fase79).
