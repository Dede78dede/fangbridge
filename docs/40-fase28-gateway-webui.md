# Fase 28 — Gateway wiring + WebUI bind (2026-12-21)

Nessun push. Base: avanti 11, HEAD 5410597. Backup pre-fase `~/backups-fangbridge/fase28-pre/` (700/600).

## 1. Gateway `llm_gateway_call`

- Chiamante unico in src: `memory_tiers.TieredMemory._llm_extract` (L1/L2/L3), che importava `fangbridge.core.gateway.llm_gateway_call` inesistente → mypy 1 errore, fallback silenzioso `[prompt[:100]]`.
- API reale: `LLMGateway.call(prompt, provider)` async → `dict{text|error}`; il tool MCP omonimo esiste in `mcp-servers/llm_gateway.py` (core llm-gateway) e nel meta-router, ma il percorso in-process è quello coerente per memory_tiers.
- Implementato wrapper sincrono tipizzato `llm_gateway_call(prompt, provider="auto") -> str` in `src/fangbridge/core/gateway.py`: delega a `get_gateway().call`, gestisce contesto sync e async (thread con loop proprio), solleva `RuntimeError` su errore provider così il fallback esistente resta valido. Segreti risolti dentro LLMGateway (env/symlink fonte unica), mai passati dall'API.
- Test mirati mock: successo restituisce testo; errore provider → RuntimeError.
- **mypy src: 1 → 0 errori** (57 file).

## 2. WebUI bind + decisione disattiva

- Default bind cambiato `0.0.0.0` → `127.0.0.1` in tre punti coerenti: `webui/server.py`, `config.py` EXPECTED_SERVICES, `utils/config_loader.py` DEFAULTS. Rimossi i `nosec B104`.
- Override documentato: env `FB_WEBUI_HOST` (config_loader FB_*) o `webui.host` in `data/fangbridge.yaml` (nessun host presente oggi → vale il default loopback, verificato `cfg.get("webui.host") == 127.0.0.1`).
- **Decisione operator (2026-12-21): WebUI per il momento disattiva.** Non avviata. Verifica: nessuna unit systemd user webui, nessun autostart webui, porta 8080 chiusa. Nulla da disabilitare; resta riattivabile manualmente.
- Nota: `uvicorn` non presente nel venv fangbridge; alla riattivazione installarlo o usare python di sistema, poi `PYTHONPATH=src python -m fangbridge.webui.server` (bind loopback di default).
- Altri bind 0.0.0.0 fuori perimetro WebUI registrati: `mcp-servers/fangbridge2api.py` (escluso/non promosso) e `fangbridge_enhancements.py` (nicchia opt-in) — da valutare se promossi oltre opt-in.
- **bandit src+hooks `-ll`: rc=0, HIGH/MEDIUM 0/0** (solo warning nosec B602 preesistenti).

## Verifiche

- mypy src 0 errori; bandit rc=0; wrapper mock OK; default host loopback OK; porta 8080 chiusa, WebUI non avviata.
- Fast suite: **83 passed, 3 skipped**.
- Contratto profili core/coding/memoria/web/proattivo/nicchia/telefono/privilegiato/sperimentale: **94/94 pass**.

## Coesione

- `docs/MATRICE-COERENZA.md`: sezione Fase 28.
- `docs/REGISTRO-SCARTI.md`: WebUI disattiva su decisione operator, riattivazione documentata.
- Rollback: ripristino file da `~/backups-fangbridge/fase28-pre/`.
