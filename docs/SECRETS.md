# Segreti least-privilege (Fase 10, 2026-12-21)

Principio: i segreti li usano i processi, mai il modello. Valori mai in prompt, transcript, repo o report.

- Fonte unica: `~/.config/fangbridge/secrets.env` (700/600, fuori repo), helper `fang-secrets list|check|run -- comando`.
- CodeWhale secret store: solo chiavi provider/search native.
- MCP core 5: avviati da `~/bin/fang-mcp-run <server> -- <cmd>` (sorgente `scripts/fang-mcp-run`), che carica dalla fonte unica **solo le variabili nominate** in `~/.config/fangbridge/mcp-secret-map.json` (600) e audita nomi/mancanti in `~/.deepseek/logs/secret-access.jsonl`, mai valori.
- Mappa core: llm-gateway → DEEPSEEK_API_KEY, GEMINI_API_KEY, OPENROUTER_API_KEY; Engram/codebase-memory/sys-core/meta-router → nessuna variabile segreta.
- Altre variabili in fonte unica (26 totali) restano disponibili solo a processi che le nominano esplicitamente via wrapper o `fang-secrets run --`.
- Subagenti/tool shell CodeWhale: niente segreti in ambiente globale. Per usare un segreto: `fang-secrets run -- <comando>` con approvazione, senza mai stampare il valore (`echo $VAR` vietato); verificare presenza con `fang-secrets list`.
- Unit systemd attive (bridge/websocket/batch/idle/engram): nessuna richiede EnvironmentFile globale; caricano via codice/symlink legacy dove serve. Drop-in con tutti i segreti evitato per least-privilege.
