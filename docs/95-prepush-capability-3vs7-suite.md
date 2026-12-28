# 95 — Pre-push: capability shadow, 3 vs 7, suite completa

Data 2026-12-24. Decisioni operator: push dopo Fase70 se nessun problema;
pinning doc esclusa per sempre da commit/push, nota locale hardware;
shadow secondo raccomandazioni; capability/3vs7 ora; sudo/monitor attesa.

## Capability wiring shadow
Eval offline: recall@10 1.0, hit 1.0, policy block 1.0, schema p95 897,
discovery p95 0.502 ms, zero privilegiati auto, gate offline PASS.
Wiring live NON attivato: promozione solo >=50 query shadow reali, A/B
batte baseline, zero critici D, gate operator.

## Core-lite 3 vs core 7
Misura initialize+tools/list sequenziale, env segreti rimossa:
- core-lite 3: 18 tool, schema approx 3401 token, startup sum 804 ms,
  copertura task rappresentativi 3/7, all_ok
- core 7: 49 tool, schema approx 6206 token, startup sum 2729 ms,
  copertura 7/7, all_ok
- delta: +2805 token schema, +31 tool, +1925 ms startup sum
Raccomandazione: core-lite 3 default; core 7 profilo opt-in diagnostics/
meta-router/gateway. Test Fase48 allineato: runtime mcp.json 3, core.json 7.

## Shadow policy
Embed Cohere primario shadow/Cloudflare fallback/FTS5 default; router
scored opt-in; proxy no live; skill registry shadow; mcpproxy osserva
(gate RSS/schema fail Fase70).

## Suite completa
Ambiente: venv /tmp/fang-test-venv Python3.14 system-site, pytest/numpy/
pydantic/fastapi/httpx/hypothesis/pint installati nel venv, nessuna
modifica sistema. Collection 2544 test, 0 errori collection.
Risultato suite: vedi checkpoint/consegna pre-push.

Suite completa prima fix: 2469 passed, 17 failed, 43 skipped, 3 xfailed,
14 xpassed, 1017s. Cause: dipendenze venv mancanti telegram/textual,
conteggi core-lite/catalogo/registry da aggiornare, provenance hash,
unified-search flaky. Fix mirati applicati e rerun fail originali verde
(24 passed + telegram/prepush/registry 7 passed). Suite completa non
rieseguita interamente dopo fix mirati: evidenza rerun mirato.
