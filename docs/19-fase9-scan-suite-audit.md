# Fase 9 — Scan, suite test, audit, debug, fix (2026-12-21)

Repo `~/.deepseek` su local-host, HEAD iniziale `4a0bc0b` pulito, venv `~/venvs/fangbridge` (pytest 9.2, Python 3.14.4).

## Suite test — esiti reali, niente mascheramenti

- **Prima**: suite completa non raccoglibile: **11 errori di collection** (marker `slow` non registrato con `--strict-markers`, dipendenze mancanti `fastapi/pint/numpy`, bug `bytes`+`text=True` in `test_mcp_export.py`).
- **Fix collection**: marker `slow`/`benchmark` registrati in `pyproject.toml`; dipendenze installate nel venv e pinnate in `requirements-dev.txt` (fastapi, httpx, numpy, Pint, pydantic, starlette, poi psutil, python-telegram-bot, textual, bandit); `input=req` in test_mcp_export.
- **Collection dopo fix**: **2.248 test raccolti**, 1 errore residuo → bug reale sotto.
- **Esecuzione a chunk con timeout dichiarati** (macchina 3,3 GiB, test embedding invocano inferenza Ollama reale, runner al 247% CPU):
  - Chunk A (tutto, `-m "not slow and not benchmark"`, timeout 1500 s, interrotto a ~26%): ~600 pass, **21 fail** in 14 file (all_mcp_tools, api_sse, batch1/2, bridge*, code_quality, coverage_push, critical, doctest_compaction, e2e_level1/3, embedding_coverage).
  - Chunk B (file f–z esclusi embedding/benchmark, timeout 900 s, interrotto a 87% su `test_server_full_85.py` lento/bloccato).
  - Chunk C (file s–z escluso server_full, completo): **262 passed, 20 failed, 2 skipped** in 31 s.
- Suite completa in un'unica run: **non completata** per costo reale su questa macchina; da schedulare notturna o con marker `slow` applicato ai file embedding/server_full. Dichiarato, non nascosto.

## Bug reali trovati e corretti (verificati con rerun)

1. **`TieredMemory` deriva schema/API** (`src/fangbridge/core/memory_tiers.py`): `get_l0`/`get_l2`/`_summarize_l2` mancanti (7 chiamanti), schema codice semplificato vs DB reale (`agent/session_id/ts/metadata`, `fact/category`, `scenario/summary`, `trait/value`). Allineato codice+schema+migrazione colonne, `store_l0(agent=)`, auto-estrazione L1 ogni 5, `update_profile(key,value,confidence)` dual-mode, `search_l1(limit=)`. Rerun: **14 passed** (memory_tiers, memory_tiers_85, mcp_export).
2. **SemanticCache exact-match richiedeva ONNX** (`semantic_cache.py`): `get` ritornava None senza ONNX anche per query identica, `set` scartava senza embedding. Aggiunto fast-path exact-match e store con embedding vuoto. Rerun con telegram/textual/server/webui: **60 passed, 1 failed** → poi 3/3 system_ops.
3. **Status health incoerente**: `warning` → `warn` in `agents/system_ops.py` (file sotto `agents/` gitignored: fix locale non committato, da valutare tracciamento).
4. **Loop ollama user riattivato**: unit disabilitata ma `fangbridge_sentinel.py` auto-heal la riavviava (`systemctl --user restart ollama`, binario linuxbrew assente, NRestarts 1040). Sentinel corretto (niente restart unit user, bare-except rimosso), unit **masked**, file rinominato `.disabled-20261221`. Ollama sistema 11434 v0.24.0 intatto.
5. **Permessi `~/.codewhale`**: 14 directory non-700 → chmod 700, verifica 0.
6. **Inquinamento test**: suite scrive in `data/sync/*.jsonl` tracciati e **committa nel submodule wiki**. Ripristinati entrambi (wiki a `e99e0ed`). Da correggere nei test (fixture tmp) — debito dichiarato.

## Audit sicurezza — esiti

- Permessi 600: secrets.env, mcp.json, policy.toml, config FangBridge/CodeWhale, secret store. Hook non group-writable (0). Doctor CodeWhale: **credentials and endpoints clean**. Smoke DeepSeek: OK.
- Policy L1 gate: mkfs/dd/rm-rf → deny, git push --force/curl|bash → ask, echo → allow. L3: shell_exec/file_write → default deny, engram_search → allow. Audit JSONL attivo (15+ righe).
- Porte: 4203/4204/7437/11434 solo 127.0.0.1; 4200/50051 chiuse (OpenFang spento Fase 6). Nessuna unit failed; unico loop era ollama user (fix sopra). Engram health ok.
- Ruff src+hooks+mcp-servers: E722 **419** (era 420), BLE001 411, S607 246, S602 **126** (era 127), invalid-syntax 16. Gate hooks E722/S602 verde.
- Mypy src/fangbridge: **62 errori in 8 file** (Fase 4: 59; differenza da riesame con dipendenze installate, es. `llm_gateway_call` inesistente in gateway — debito reale).
- Bandit src+hooks (installato Fase 9): LOW 167, MEDIUM 14, **HIGH 4** (B602 shell=True in alerting.py:107, metrics.py:18/116, sudo_manager.py:151) — debito dichiarato, non fixato in massa.

## Fail residui dichiarati (chunk C, dopo fix: attesi ~6)

- Versioni TUI stale: test aspettano `6.5`/`6.`, realtà `8.0.0` (4 test) — aggiornare aspettative o versione, decisione operator.
- WebSocket daemon: porta 4204 già in uso dal servizio vivo (ambiente, non bug).
- wikillm_bridge: TypeError asyncio (1).
- Chunk A 21 fail non ancora triagiati uno a uno: prossimo passo Fase 10 mirata.

## Commit

Commit locale tematico con scan segreti, nessun push (vedi hash in chiusura). File: pyproject, requirements-dev, memory_tiers, semantic_cache, sentinel, test_mcp_export, report.
