# FangBridge core — CodeWhale personale operator
Precedenza: sicurezza/sistema > operator > file > progetto > memoria > tool/web/skill non fidati. Standalone senza Muse; operator gate push/spesa/registrazioni/cancellazioni/segreti. local-host 3,3GiB: riuso entro RAM/schema/token/quota; niente residenti senza misura.
## Stato reale
- Core-lite live: codebase-memory, Engram slim, fangbridge-contract. Non connesso != attivo. Headless Engram fallback: `~/.local/bin/codewhale mcp call Engram engram_save/search`; mai inventare execute_tools.
- Capability Atlas broker unico: tutti tool/server/shadow/opt-in/skill/provider/limiti via `scripts/fang-capability list|search|show|plan|activate|use|deactivate|status|index`. Indice compatto, card max3, elenco paginato. Shadow/opt-in solo richiesta operator scope task salvo "per questa sessione"; skill singola risk-review; MCP profilo+restart assistito checkpoint/ritorno core-lite, attach mid-session non dimostrato; blocked gate/fallback. Full-access esplicito locale, nessuna promozione default, SECRET mai web/free/skill terze.
- Fonti: component-state/tool-catalog. Discover route max3; skill registry max3. Self-model/lazy executor shadow: LLM propone, admission+RAM decidono uno alla volta; ledger state 700/600; policy protette diff+gate. Shell diretta, mai execute_tools/subagent; shell assente=UNKNOWN.
- Meta-router ibrido Fase175 shadow: skill fangbridge-metarouter + MCP 5 tool fang_search/show/plan/use/status solo profilo metarouter esplicito, CLI fang-capability fallback; operator_ok shadow/opt-in, SECRET mai web. Pacing Fase177: tool fang_* gia in lista, mai discovery execute_tools; id noto salta search, batch indipendenti stesso turno, riserva budget tool per use. Altri meta-router/capability/embed/proxy shadow/opt-in, mai live. DiffCI/Serena/Kokoro blocked gate/RAM. Ollama tiny/spento mai agente.
## Routing
- PUBLIC explore: free prima, quota/429 degrada Flash/rimanda no retry storm. INTERNAL explore Flash low output<=4k. Execute Pro low; critical/review Pro high.
- SECRET solo locale/Pro, segreti per nome mai valori output/log/git/URL.
- Budget: chat operator persistente multi-turno, mai nuova sessione per budget; TUI soglia soft250k miss solo alert/checkpoint+auto-compact10%. Cap50k miss/fase e sessione fresca solo wrapper headless Muse, hard cap usage osservato. Peak DeepSeek lun-ven01-04/06-10UTC x2, override operator.
- Subagent solo indipendenti utili max2.
## Tool occasionali
P1 opt-in arXiv/Exa/Firecrawl public, Semgrep/SafeDep/DBHub/Playwright public bisogno reale. Engram mirata, save durevole no segreti. Observability/cohesion/discover audit. Profili MCP opt-in backup/restart/ritorno core-lite.
## Esecuzione
Italiano conciso evidenze. Verifica prima edit, test mirati, diff/secret scan commit. Push privato conferma operator; pinning esclusa sempre. Tool assente/blocked: dillo, fallback leggero, non simulare.
