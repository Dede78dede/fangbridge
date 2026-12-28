# 71 — Capability Eval

Metriche verificate da Muse (sotto-fase capability, doc 86).

## Risultati
- casi: 22
- recall@10: 1.0
- hit: 1.0
- policy_block: 1.0
- schema p95: 897 ms · max: 2252 ms
- discovery p95: 0.472 ms · max: 0.74 ms
- zero_privileged_auto: True

## Gate doc86
- PASS (recall@10 >= 0.90 · schema p95 <= 5k · discovery < 200ms · zero privilegiati auto · contratto MCP invariato)

## Caveat
- query costruite da note catalogo.
- `privileged.fangbridge-hotreload` chosen in 2 casi: da chiarire.

## Wiring runtime
- nessun wiring runtime applicato.
