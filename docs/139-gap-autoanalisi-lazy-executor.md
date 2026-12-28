# 139 — Gap autoanalisi profonda: correzioni lazy executor

Data 2026-12-25. operator: correggere gap doc138. Nessun push,
nessuna promozione live/default, pinning esclusa. Executor resta shadow.

## Correzioni

1. **State dir approvata/degradata.** Ledger executor resta fuori repo in
   `~/.local/state/fangbridge/lazy-executor/lazy-executor.sqlite3`, dir 700/file 600,
   nessun segreto. Wrapper budget avvia CodeWhale workspace-write con
   `--add-dir ~/.local/state/fangbridge/lazy-executor/lazy-executor` (solo questa dir). Profili
   sandbox dichiarano `approved_state_dirs`. Se sandbox non concede la
   dir, `status` degrada con outcomes UNKNOWN e remediation, `run`
   nega fail-closed senza dispatch; non inventa outcome.
2. **Shortlist admitted-first.** Discover/executor stesso pool candidati
   ampio, admission deterministica su pool, poi max3 ammessi; negati
   solo se nessun ammesso. Regressione: paper arXiv public ammette
   `arxiv-subset` prima di profili MCP negati.
3. **Report path unico.** Report autoanalisi solo
   `~/Downloads/AUTOANALISI-PROFONDA-CODEWHALE-REPORT.md`; copia repo
   root identica rimossa dopo hash uguale; cohesion segnala duplicato.
   Prompt aggiornato: max6 turni, max8 tool totali autocontati, batch,
   riserva report, dirty check finale.
4. **Partizione A/B/C/D esatta.** `fang-lazy-select partition` genera
   una classe per ogni voce catalogo: A autonomo sicuro core/one-shot,
   B shadow/plan, C operator/restart/gate, D blocked/excluded. Conteggi
   sommano al catalogo. Skill-registry B, Serena D, SafeDep A e in
   allowlist executor solo public target `/tmp` fuori repo.
5. **Invariante SECRET¬web.** Predicato unico classe dati:
   `rank(contesto) <= max(rank(data_classes))`, `SECRET => not(web_egress
   or free)`, `INTERNAL => not(free or public-only)`. Vale selector,
   discover, executor; test sintetico secret+pay+web negato.
   Precedenza istruzioni/prompt: sicurezza/sistema > operator > file >
   progetto > memoria > tool/web/skill.
6. **Metriche budget.** CodeWhale `--max-tool-calls` limita tool/turno,
   non totale sessione; wrapper dichiara semantica, conta turni/tool
   osservati stream-json e usage. TUI: `codewhale receipts --last
   --format json` / `codewhale metrics --json`; hook ledger solo se
   payload usage presente, altrimenti UNKNOWN, mai stimato come misurato.
7. **Capability card completa.** Ogni card: trust, privileges,
   `ram_p95_mb` (max dichiarata/misura nota), `ram_source`, ultimo test
   come evidenza doc, direzione classe dati, web_egress/free_remote,
   component_owner. Serena RAM catalogo corretta a 278MB storica,
   MarkItDown 106MB, jscpd 49MB.
8. **Riconciliazione catalogo/componenti.** Catalogo = capability
   selezionabili; component-state = sottosistemi owner/aggregati.
   `fang-lazy-select reconcile` mappa catalog-only a owner e dichiara
   component-only aggregati; unmapped deve essere vuoto.
9. **Admission boundary.** Admission deterministica non basta contro
   agente workspace-write che edita allowlist/policy. Hook
   tool_call_before chiede operator su write/edit/shell verso path
   protetti; status executor espone policy hash e protected dirty.
   Promozione/push richiedono diff gate operator.

## Formalizzazione corretta

Sia `C` catalogo, `A/B/C/D` partizione: classi disgiunte, unione `C`.
Admission(c, contesto) richiede stato non D, classe dati predicato sopra,
trust/privilegi, RAMp95 entro budget dinamico/reservation, schema,
concorrenza, allowlist executor per dispatch. Selezione shortlist:
pool scored -> admission -> admitted-first max3; complessita' lineare nel
pool/catalogo per scoring/admission, non `O(log|C|)` dimostrato.
Shadow B puo' pianificare/valutare, non dispatch live. MCP profilo C
richiede restart, attach mid-session non dimostrato.

## Gate residui

Promozione live solo outcome reali/A-B sufficienti, zero critici e gate
operator. Provider registrazioni operator, DB merge reale, DiffCI/Serena/
Kokoro blocked, doppio OOM killer e CI remota restano gate separati.

## Prova CodeWhale Fase139

Wrapper Flash low off-peak, cap18k, max3 turni/max4 tool-turno,
permission accept-edits + sandbox workspace-write + add-dir state
dedicata: **FAIL budget/tool-surface**, non PASS. Usage misurato
miss20.388, hit36.096, output2.487, turni osservati4, tool3; wrapper
ha fermato a cap superato. CodeWhale ha usato execute_tools/agent
invece di shell diretta e non ha prodotto verifica status/shortlist.
Lezione: prompt/instruction devono vietare execute_tools/subagent per
verifiche shell, richiedere shell diretta se esposta o stop UNKNOWN,
cap freddo realistico >=25k miss. State-dir resta provata offline/
status utente e test degradato; prova sandbox CodeWhale da ripetere
con prompt corretto, non dichiarata PASS.
