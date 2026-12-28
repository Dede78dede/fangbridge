# Fase 14 — Catalogo MCP: inventario, contratto, potatura (2026-12-21)

## Inventario dimostrato
- Catalogo `mcp-catalog.json` (600, fuori repo): **115 server** — active 15, experimental 98→97, deprecated 2→3 dopo potatura.
- Core attivo `mcp.json`: 5 (Engram, codebase-memory, sys-core, llm-gateway, fangbridge-meta-router), invariato.
- Profili: coding 4, memoria 1, web 5, telefono 2, privilegiato 3, sperimentale 99→97. Nessun duplicato tra profili.
- File server mancanti: **0** (tutti gli args .py/.js/.sh esistono). Comandi: python3 113, npx 2 (playwright, chrome-devtools), wrapper fang-mcp-run 5 (core).
- Segreti nominati in catalogo: solo 3 server sperimentali con env vuote (writer: JULES_API_KEY; roma/mixture: GEMINI+DEEPSEEK) → corretti in `_secrets` nominati, env svuotata. Nessun valore presente.
- Rischio privilegi: profilo privilegiato = credentials (creds_get/set/delete), autonomy, shell (tool `fang`); telefono = android_shell/tap/type/sms + dbus_send. Restano opt-in, mai nel core; canale remoto già default-deny (Fase 3).

## Test contratto (initialize + tools/list, nessun tool chiamato, env senza segreti)
**15/15 pass** sui profili non sperimentali:
- coding 4/4: code-quality 4 tool, codegraph 2, sympy 5, math 2.
- memoria 1/1: memory-full 11 tool (~3 s avvio).
- web 5/5: playwright 24 tool (npx, ~6 s), websearch 1, unified-search 1, arxiv 3, markitdown 1.
- telefono 2/2: android 24 tool, claw-dbus 3.
- privilegiato 3/3: credentials 5, autonomy 2, shell 1.
- Nota onesta: primo harness si è bloccato sul processo playwright (pipe stderr); harness corretto con timeout rigido e kill di gruppo, poi 15/15. Lo script committato usa la versione corretta.

## Potatura curata (backup `~/backups-fangbridge/fase14-catalogo-20261221-172915/`, 700/600)
1. `fangbridge-unified-gateway` e `fangbridge-metaorch` (deprecated) rimossi dal profilo sperimentale; restano in catalogo come deprecated.
2. `fangbridge-unified-memory` marcato deprecated: duplicato tier memoria fuori profilo; scelto memory-full (contratto verificato 11 tool).
3. Env vuote → `_secrets` nominati su writer/roma/mixture (catalogo + profilo).
- Core 5 invariato. Catalogo/profili restano fuori repo a 600 (contengono riferimenti env).

## Strumenti
- `scripts/fang-mcp-contract-test [profilo...]` (+ `~/bin/`): contratto ripetibile, exit 1 se fail. Riverificato coding+memoria 5/5.
- `fang-mcp-profile current`: server attivi in mcp.json (verificato: core 5). Da TUI CodeWhale: `fang-mcp-profile apply <profilo>` poi **riavviare la sessione** per caricare il nuovo set MCP; `apply core` per tornare al core.

## Residuo dichiarato
- 97 server sperimentali non testati a contratto: testarli in blocco solo con timeout e isolamento (alcuni possono toccare rete/telefono); consigliato a lotti per profilo futuro.
- Duplicazione funzionale websearch vs unified-search (1 tool ciascuno): tenere entrambi finché metriche uso non decidono.
