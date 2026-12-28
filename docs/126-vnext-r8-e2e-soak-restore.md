# 126 — vNext R8 E2E/soak/restore

Data 2026-12-25. Nessun push; CodeWhale solo test finale separato autorizzato
operator dopo R8, non parte di questo commit.

## E2E offline coerente
`scripts/fang-e2e-check [--json]`: cohesion, discover audit/route max3,
budget/quota internal no-free, memory merge gate denied, gateway catalog
free-first, hook smoke HOME temporanea, restore drill sintetico, soak
sintetico. Nessuna rete/CodeWhale/scrittura dati reali; PASS/FAIL per check
con evidence counts. `verify_all.sh` riscritto: default E2E offline,
suite completa solo `--full` esplicito (vecchio script contava sintassi,
ingoiava import error, sondava WebUI/OpenFang/timer obsoleti).

## Soak bounded
Vecchio `scripts/soak_test.py`: 1h LLM di default, capture illimitata,
success substring, p95 index overflow, sleep oltre deadline, CSV fragile.
Fix `fangbridge.soak.run_soak`: deadline monotona, cancel cooperativo,
max iterations, percentili interpolati corretti, errori registrati;
default CLI 60s sintetico, MCP reale solo `--mcp` esplicito con handshake
strict + run_bounded + outcome_unknown su timeout.

## Restore drill
`fangbridge.restore_drill` + `scripts/fang-restore-drill`: dati sintetici
config/ledger/skill-lock, backup tar.gz manifest SHA256 mode 600, restore
sandbox con rifiuto path-traversal/link, verifica hash. Dati reali mai
toccati; restore reale resta gate backup/rollback operator.

Residui: soak live lungo e restore reale solo gate/evidenza; E2E CodeWhale
test identità finale separato budget minimo. Rollback revert commit.
