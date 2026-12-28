# 107 — Fase82 discoverability/coesione equilibrata

Data: 2026-12-25. Obiettivo operator: massimo riuso lavoro fatto, risparmio
token/budget, free tier, metarouter/skills/tools utili quando servono;
intelligente/coeso/integrale/equilibrato, hardware/token limitati.
Uso personale standalone, Muse diretto, nessun push senza conferma,
pinning esclusa per sempre.

## Problema misurato
Autoanalisi CodeWhale: input ~412k, miss ~59k, 15 turni, tool nuovi non
trovati. Cause: istruzioni global_compact+global+briefing+memory ~20k char
stale/contraddittorie (Ollama routing, fang_call assente, 92 MCP, skill 276),
Engram core senza save, P1 CLI non discoverabili, budget TUI cap 50k soft.

## Soluzione bilanciata (riuso, niente accumulo)
- `instructions/fangbridge-core.md` unico file CodeWhale ~2,9k char;
  global/global_compact superseded storici non caricati; memory.md compatta.
  Token istruzioni sessione ridotti circa 75% stimato.
- `config/tool-catalog.json` 42 voci occasionali: quando/comando/classe/
  costo free-pay-local/RAM/schema/tags/doc/gate. Stato coerente
  component-state; blocked/excluded conservati ma mai suggeriti default.
- `scripts/fang-discover search|route|show|list|briefing|audit`: max3,
  gate duri default RAM<=250MB schema<=3500, classe dati, degradazione
  free quota->Flash/rimanda, heavy/blocked solo esplicito.
- Hook message_submit aggiunge max3 discover pertinenti, blocco <=1200 char.
  Skill registry resta CLI on-demand max3 (scan ~0,9s, non ogni messaggio).
- Engram core slim `engram_search/save` schema <1,2k char vs native4 ~7,4k
  e bridge legacy 7 tool sync; save limiti/no-segreti/scope project.
  Legacy sync solo `FANG_ENGRAM_BRIDGE_FULL=1` profilo esplicito.
- Briefing/capabilities/zero-cost rigenerati da stato reale: Ollama off/tiny
  mai agente, zero-cost default off, free solo public, mode CLOUD_FREE.
- Budget: explore public -> free (fix Flash pay), cap interattivo TUI
  20k miss/sessione warn70/stop-istruzione100, usage cumulativo delta ledger
  anti-doppio-conteggio; wrapper headless cap duro 50k/fase invariato.
- Free-router chat schema/guard solo public (internal prima falliva pool).
- Cohesion check esteso catalogo/core/memory/config instructions/docs107.

## Gate e degradazione
RAM/schema/token-miss/quota/costo in catalogo/routing/eval. Playwright
419MB heavy esplicito; Serena/DiffCI/deja-vu/headroom/Kokoro blocked con
valore occasionale registrato, non scartati per uso raro. Profili MCP
opt-in temporanei backup/restart/ritorno core-lite; privilegiato gate operator.
Nessun daemon nuovo, core-lite resta 3 MCP, schema core stimato ~3,4k tok.

## Verifica/rollback
Test Fase82 + subset budget/cohesion/free-router, fang-discover audit/route,
briefing/capabilities rigenerati, Engram save/search reale, CodeWhale config
doctor/instructions, secret scan diff. Rollback: backup config Fase82,
revert commit, zero-cost/briefing rigenerabili, Engram nota test resta.
