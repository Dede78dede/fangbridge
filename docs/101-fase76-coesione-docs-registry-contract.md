# 101 — Fase76 coesione docs/registry/contract, stato live/shadow

Data: 2026-12-24. Sequenza Fasi71-76 autorizzata operator, Muse diretto,
nessun push/live/default, pinning esclusa per sempre, sudo/monitor
invariati.

## L0 drift misurati su local-host (prima dei fix docs)

- Catalogo reale `mcp-catalog.json`: **120 voci (78 active, 31 excluded,
  8 experimental, 3 deprecated)**; docs storiche dicevano 119/77: drift
  corretto in COESIONE/README appendici Fase76.
- Profili: core-lite 3, core 7, coding 24, memoria 7, web 9, proattivo
  12, nicchia 14, telefono 2, privilegiato 19, matematica 6 (2
  experimental dichiarati), sperimentale 0. `mcp.json` runtime =
  core-lite 3 (codebase-memory, Engram, fangbridge-contract).
- Server profilo fuori catalogo ma legittimi esterni dichiarati:
  Engram, codebase-memory, sys-core, llm-gateway,
  fangbridge-meta-router, context7. Prima erano drift silenzioso, ora
  allowlist esplicita nel check.
- `fangbridge-free-router` active fuori profilo: opt-in Fase60
  dichiarato, non drift.
- Nessun excluded/deprecated in profili attivi; numerazione docs
  80-101 contigua senza duplicati dopo Fasi71-76 (96-101).
- COESIONE/README avevano sezioni storiche Fase26 (core 7, catalogo
  115) superate: marcate come storiche, stato corrente in testa/
  appendice con fonte unica.

## Fonte unica e check

`config/component-state.json`: stato per componente
live/shadow/opt_in/blocked/excluded con doc di riferimento. Shadow
(meta-router, capability-discovery, embed-shadow, proxy-shadow,
skill-registry, transcript-recall, context-compression) e blocked
(deja-vu, headroom, p1-candidates) mai dichiarati live.
`src/fangbridge/cohesion_check.py` + `scripts/fang-cohesion-check`
read-only: catalogo/profili/runtime, esterni dichiarati, experimental
solo matematica, docs 80-101, componenti in COESIONE, P1 non
installati, test Fasi71-76 presenti. Exit 1 su drift: usabile come
gate subset CI sequenziale leggero (contract MCP invariato, schema
core-lite invariato: nessun server/tool aggiunto in Fasi71-76).

Docs aggiornate in questo lotto: COESIONE (stato corrente integrale),
README (chiusura Fasi71-76), TEST_REGISTRY (test reali 71-76),
REGISTRO-SCARTI (blocked/scarti 71-76 con riattivazione),
MATRICE-COERENZA (una autorita' per funzione).

## Verifica

local-host 2026-12-24: fang-cohesion-check ok=true findings=[], catalogo
120 (78/31/8/3), profili core-lite 3/core 7, docs 80-101 contigui;
unittest Fasi71-76+Fase66 24 passed. Secret scan diff: 0 segreti reali. Rollback: revert commit
Fase76; nessun dato persistente, nessun profilo/config runtime toccato.

## Pacchetto decisionale operator

1. Push privato Fasi71-76 (6 commit locali) con riverifica PRIVATE
   subito prima: gate operator, non eseguito.
2. Download esterni pinnati+hash: deja-vu, headroom wheel, candidati P1
   in ordine doc98: gate operator uno alla volta.
3. Wiring live shadow (capability, meta-router, embed, proxy, skill,
   transcript-recall, compressione): solo eval reali + gate.
4. Sudo/monitor: invariati, attesa operator. Pinning: esclusa per sempre
   da commit/push per decisione registrata.
5. Check-in metriche 2027-01-04: soglie alert Fase75, outcome trigger,
   REGISTRO-SCARTI review.
