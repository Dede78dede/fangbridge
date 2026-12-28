# Fase 10 — Segreti least-privilege + integrazione FangBridge efficace (2026-12-21)

Attesa Fase 9: working tree sporco fino a commit `743e865`, poi pulito; solo allora modifiche.

## Implementato e verificato su local-host
- Wrapper `scripts/fang-mcp-run` (+ `~/bin/fang-mcp-run`): carica da fonte unica `~/.config/fangbridge/secrets.env` solo variabili nominate in `~/.config/fangbridge/mcp-secret-map.json` (600), exec server, audit nomi/mancanti in `~/.deepseek/logs/secret-access.jsonl`, mai valori.
- `mcp.json` core 5 riscritto (backup `~/backups-fangbridge/fase10-20261221/mcp.json.bak`, JSON valido, 600): tutti i server via wrapper, env chiavi vuote rimosse. Mappa: llm-gateway → DEEPSEEK/GEMINI/OPENROUTER; altri core → nessuna.
- Verifica: llm-gateway vede le 3 variabili nominate; sys-core nessuna `*_API_KEY` (no leak); audit JSONL corretto; `fang-secrets check` 700/600, 26 variabili; Engram health ok; smoke CodeWhale DeepSeek OK; systemd-analyze verify unit attive rc=0.
- Unit attive: nessun EnvironmentFile globale aggiunto (least-privilege); mappa/documentazione in `docs/SECRETS.md`. Nessun riavvio rischioso.
- Subagenti: regola documentata `fang-secrets run -- comando` con approvazione, mai stampare valori, in `docs/SECRETS.md` e `docs/INTEGRAZIONE-CODEWHALE.md`.
- Integrazione minima: profili MCP documentati (`fang-mcp-profile`), ricerca archivio OpenFang `scripts/openfang-search.sh` (+ `~/bin/openfang-search`) verificata su JSONL.

Valori segreti mai letti in output/report. Nessun push.
