# Fase 30 — Correzione 33 fail + 8 timeout suite

Data: 2026-12-21. Base: master allineato origin `76abfea` (Fase 29). Esecuzione sequenziale singola su local-host, mai parallela. Nessun push.

## Conteggi prima → dopo

- Prima (Fase 29, per-file timeout 60s): 2.239 test/244 file, 1.785 passed, **33 failed**, 18 skipped, **8 file timeout**.
- Dopo: tutti i 25 file con fail riverificati verdi; gli 8 file timeout marcati `slow` e verificati con timeout lungo. Nessun fail residuo noto nei file toccati.
- Fast suite CI: **83 passed, 3 skipped**. Contratto profili: **94/94 pass**. Working tree pulito dopo i test (solo modifiche Fase 30).

## Bug reali corretti nel codice

- `fangbridge_sequential`: usava `SequentialChain()` vuota (history sempre `[]`) → `standard_chain()`. E2E level1: 3 passed.
- `gateway.call`: con `PROVIDERS=[]` IndexError → ritorna `{"error": "No LLM providers configured"}`.
- `memory_tiers.store_l0`: colonna `metadata` esisteva in schema ma non in API → parametro `metadata` + esposizione in `get_l0`.
- `pint_units`: implementata `convert_to_mb()` (GB/MB → MB float).
- `fangbridge_dashboard`: server HTTP avviato a import-time → guard `main()`/`__main__`, import senza side-effect.
- `__version__` 6.1.1 → **8.0.0**, allineata a `pyproject.toml`.
- `tests/conftest.py`: `src/` in `sys.path` (import `fangbridge` senza PYTHONPATH esterno).

## Test obsoleti aggiornati alla realtà Fasi 17–28 (con evidenza)

- SSE/tui-bridge/websocket: demoni spenti, core stdio 7 server → assert assenza da core, porte 4203/4204 chiuse, Engram 7437 aperta.
- Bridge `status()` è sincrono → rimossi `asyncio.run(...)` in 5 file.
- Registry: core == 7, catalogo active >= 70; args wrapper `fang-mcp-run` parsati correttamente.
- Orfani MCP: registrati da core+catalogo+profili; 57 file legacy/manuali/demoni fuori catalogo elencati in `docs/REGISTRO-SCARTI.md` (Fase 30).
- Versione TUI: assert `8.` invece di `6.5`/`6.`.
- Doctest compaction: `doctest.testmod` invece di `testfile`.
- Math rigor: `cosine_similarity` in `utils/math_utils.py`.
- Memory tiers: `extract_l1_from_l0` (nome reale).
- Pint ECONOMY: `RAM_ECONOMY` + `check_ram_threshold`.

## Timeout / slow

Marcati `pytest.mark.slow` (notturni): all_mcp_tools, batch1, coverage_push, e2e_level3, embedding_coverage, mcp_real_coverage, property_advanced, server_full_85, più e2e_level1 e sentinel_scan.

Verifica slow con timeout lungo, sequenziale:

| File | Esito |
|---|---|
| embedding_coverage | 21 passed, 1 skip ONNX assente (escluso Fase 23) |
| batch1 | 12 passed, 1 skip doctor diagnose hang >90s (non promosso Fase 20) |
| property_advanced | 6 passed in 6,3s |
| server_full_85 | skip modulo: WebUI disattiva per decisione operator (Fase 28), pagine appese |
| coverage_push | 142 passed dopo fix bridge sync |
| all_mcp_tools | 74 passed, 7 skipped in 89,6s |
| mcp_real_coverage | 105 passed, 4 skip demoni dashboard/tui-bridge, 3 xfailed, 13 xpassed |
| e2e_level3 | 5 passed; engram_sync timeout test 60→240s (sync reale 197,6s) |
| e2e_level1 | 3 passed |
| sentinel_scan | 1 passed in 14,1s (timeout test 60s) |

Skip giustificati e registrati: ONNX assente, doctor hang, WebUI disattiva, demoni non-MCP (dashboard/websocket/tui-bridge).

## Git

Commit locale Fase 30 con scan segreti staged pulito, **nessun push** in attesa approvazione operator. Backup pre-fase su PC: `~/backups-fangbridge/fase30-pre/`.
