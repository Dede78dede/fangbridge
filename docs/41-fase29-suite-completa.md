# Fase 29 — Suite completa e test inquinanti

Data: 2026-12-21. Repo avanti 12 prima della fase, HEAD `2a42e72`. Push finale autorizzato da operator.

## Ripresa dopo blocco
- local-host confermato acceso da operator; connessione ripristinata 20:29 CET, load 0,09, RAM disponibile 2,1 GB, nessun processo pytest orfano.
- Il log per-file risultava in realtà completato (`DONE`): l'esecuzione era proseguita su local-host durante l'irraggiungibilità SSH.

## Isolamento test inquinanti
- `FB_WIKI_DIR` / `FB_SYNC_DIR` override env in `wikillm.py` / `memory_sync.py` (default invariati).
- `tests/conftest.py`: tmp dir per sessione pytest per sync/wiki.
- 4 file test aggiornati env-aware; `data/sync/*.jsonl` (14 file runtime) rimossi solo dall'indice git, file intatti, già gitignored.
- Verifica ripresa: `test_memory_sync + test_integration_memory_sync_consumer` 10 passed, nessuna contaminazione working tree.

## Suite completa per-file
- Raccolta: **2.239 test, 244 file**.
- Esecuzione per-file timeout 60s: **207 file rc=0, 25 file con fail, 8 timeout, 4 senza test/skip-only**.
- Totali dai riepiloghi completati: **1.785 passed, 33 failed, 18 skipped** (timeout esclusi dai totali).
- Timeout (slow, da marcare/eseguire notturni): all_mcp_tools, batch1, coverage_push, e2e_level3, embedding_coverage, mcp_real_coverage, property_advanced, server_full_85.
- File con fail registrati come residuo: api_sse, batch2, bridge_coverage/85/final2, code_quality, critical, daemon_systemd, doctest_compaction, e2e_level1, gateway_edge, hands_agents_tools, integration_memory_tiers_auto, math_rigor, mcp_management, mcp_full_coverage, mcp_server_coverage, new_modules_deep, pint, tui_cli, tui_comprehensive, tui, tui_rendering, websocket_daemon, wikillm_bridge.
- Nessun fix affrettato sui fail preesistenti: classificati per fase successiva mirata; fast suite e contratto profili restano verdi dalle fasi precedenti.

## Git e push
- Commit locale Fase 29 con scan segreti staged; verifica GitHub `example-owner/fangbridge` PRIVATE immediatamente prima del push; push master autorizzato da operator. Range/HEAD riportati in chat e nel commit successivo se necessario.
