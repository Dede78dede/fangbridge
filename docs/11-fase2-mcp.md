# Fase 2 — Nucleo MCP e profili (2026-12-21)

## Implementato su local-host
- Snapshot: `~/backups-fangbridge/fase2-20261221-154524/mcp.json` (600).
- Inventario: 120 server registrati, 11 attivi prima; `mcp.json` conteneva env con chiavi in 5 voci → trattato 600, mai stampato, non committato.
- **Core sempre attivo (5)** in `~/.deepseek/mcp.json` (600): Engram, codebase-memory, sys-core, llm-gateway, fangbridge-meta-router.
- **Catalogo** `~/.deepseek/mcp-catalog.json` (600, non caricato): 115 voci con `_profile` e `_status` (active/deprecated/experimental). Deprecated: fangbridge-unified-gateway, fangbridge-metaorch.
- **Profili** `~/.deepseek/mcp-profiles/` (dir 700, file 600): core 5, coding 4, memoria 1 (fangbridge-memory-full; unified-memory in catalogo come alternativa), web 5, telefono 2, privilegiato 3, sperimentale 99.
- Conteggio: core 5 + catalogo 115 = 120. JSON tutti validi.
- Script `~/bin/fang-mcp-profile` (anche `scripts/fang-mcp-profile` nel repo): `list`, `show <profilo>`, `apply <profilo|core>` con backup automatico timestamped 600 e validazione JSON. Riavviare CodeWhale dopo apply.

## Verifica
- Engram health `{"service":"engram","status":"ok"}`.
- `fang-mcp-profile apply core` OK; smoke `codewhale exec` senza override: **OK** rc=0.
- Fuori dal core ora: credentials/autonomy/claw-dbus (profili opt-in), playwright (web), gateway/metaorch duplicati (deprecated in catalogo).

## Git
- Commit locale `8e8fc3d feat(mcp): nucleo core 5 e profili opt-in con fang-mcp-profile` (script + .gitignore per mcp-catalog.json/mcp-profiles/). Nessun push: locale avanti 1 su origin, in attesa approvazione.
- `mcp.json` già gitignored; catalogo/profili esclusi perché possono contenere env segreti.

## Rollback
`cp ~/backups-fangbridge/fase2-20261221-154524/mcp.json ~/.deepseek/mcp.json` oppure `fang-mcp-profile apply core`.
