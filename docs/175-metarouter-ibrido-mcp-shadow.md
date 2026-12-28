# Doc175 — Fase175 meta-router ibrido MCP shadow

Implementa doc174. Stato: **shadow**, nessuna promozione a
core-lite/default, nessun push in questa fase.

## Componenti
- `mcp-servers/fangbridge_metarouter.py`: MCP stdio su
  `fang_mcp_common.serve`, esattamente 5 tool `fang_search`,
  `fang_show`, `fang_plan`, `fang_use`, `fang_status`. Atlas in cache
  lazy al primo uso. Search/show/plan/status read-only, search max3.
- `skills/fangbridge-metarouter/SKILL.md`: skill light (trigger,
  workflow, quando NON usarlo, full-access, blocked, CLI fallback,
  rollback), eccezione `.gitignore` per tracciarla.
- Profilo shadow `metarouter`: esempio sanitizzato
  `config/examples/mcp-profiles/metarouter.json` (solo nomi, Fase147)
  + profilo locale gitignored con command reale; catalogo MCP
  `fangbridge-metarouter` `_status=experimental` (Atlas: shadow) in
  esempio e locale. Core-lite invariato (3 server).
- Catalogo `metarouter-mcp` shadow + componente `metarouter-mcp`
  shadow; cohesion docs80-175, profilo experimental dichiarato,
  test Fase175 in CI.

## Admission fang_use
Delega ad Atlas `use` (allowlist SAFE_USE/lazy-executor, argv fissi,
niente shell/comandi catalogo liberi). Obbligatori `id`+`data_class`;
scope `task|session` default task; shadow/opt-in senza `operator_ok`
-> `needs_operator_ok`; full-access non esposto e non sostituisce
`operator_ok`. Args: array <=4 stringhe <=500 char (totale <=2000),
`args[0]`=query/espressione, valori secret-like rifiutati senza eco/
log; timeout positivo cappato 60s con flag; output stringhe cappate
8000 char con `output_truncated`, `argv` rimosso dalla risposta.
SECRET verso web/free/skill -> `deny` Atlas; l'adapter fa vincere il
deny classe-dati su `needs_operator_ok` (precedenza plan Atlas).

## Misure (local-host, 2026-12-26, python3 sistema)
- Schema tools/list: 1255 char JSON compatto, ~314 token stimati
  (chars/4), gate <700 PASS. Catalogo `schema_tokens=314`.
- Processo dopo initialize+tools/list+status+search (Atlas costruito,
  592 card): PSS 18,7MB, RSS 29,7MB da `/proc/<pid>/smaps_rollup`,
  gate PSS <80MB PASS. Catalogo `ram_mb=30`.
- Conteggi: capability86 componenti67 MCP121 profili12 skill289
  provider15; runtime core-lite invariato 3.

## Abilitazione e rollback
Abilitazione esplicita operator: profilo `metarouter` (entry locale
`fangbridge-metarouter`) + restart assistito CodeWhale; attach
mid-session non dimostrato. Rollback: rimuovi entry dal profilo
`metarouter` (o torna core-lite) + restart; CLI Atlas resta canonica.
Promozione a default/core-lite: solo outcome reali + gate operator.

## Verifica
`tests/test_fase175_metarouter.py`: initialize/tools-list schema<700,
search/show/plan/status, use shadow senza operator_ok negato, SECRET
web negato, SymPy INTERNAL ok (`x+x` -> `2*x`), cap output/args/
timeout, PSS<80MB, catalogo/componente/profilo/skill shadow.
Cohesion/discover/leak/diff in chiusura fase (report commit).

## P0 A/B 2026-12-26 (post-commit 9b4f27b, sabato off-peak)
Design: 3 varianti, stessi 9 task in un batch prompt compatto
(semplice 17+25; shadow count+3 esempi; Serena blocked/fallback;
Wolfram PUBLIC integrale x^2; SymPy INTERNAL x+x e x^2-1; skill
python-testing risk/trigger; git proposal auto_commit=false; plan
JSON ready_to_act=false; arXiv PUBLIC titolo o BLOCKED+free route).
Stesso wrapper `scripts/fang-codewhale-budget`: Flash/low
(`--task explore --data-class internal`), cap 25000 cache-miss/run
(fasi `fase175-ab-a/b/c`), max-turns 15, max-tool-calls 8,
max-total-tool-calls 40, max-output 6000, compression never,
full-access. `operator_ok=true` solo per shadow/opt-in in questo test;
nessun commit/push/promozione/modifica repo dalle run (verificato
`git status`: solo pinning doc preesistente).
- A originale: core-lite, tool nativi, vietati Atlas CLI/metarouter.
- B Atlas: core-lite + `scripts/fang-capability` CLI.
- C MCP: core-lite+`fangbridge-metarouter` (4 server verificati con
  `codewhale mcp list/tools`) via `--config` alternativo transitorio
  (copia 600 della config utente con solo `mcp_config_path` diverso,
  shim passato a `--codewhale`, cancellata dopo la run); `mcp.json`
  core-lite intatto. Il profilo `metarouter` da solo e' 1 server e
  `fang-mcp-profile apply` fonderebbe core(7)+1, non core-lite+1:
  il `--config` documentato e' la via headless fedele.

| variante | input | hit | miss | miss/task | output | reasoning | turni | tool obs. | latenza s | RSS max MB | costo USD est. | qualita'/9 | critici |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A originale | 103716 | 90752 | 12964 | 1440 | 3313 | 1665 | 6 | 10 | 34,42 | 214 | 0,004205 | 5 | 0 |
| B Atlas CLI | 195212 | 178176 | 17036 | 1893 | 3702 | 1752 | 10 | 9 | 79,26 | 220 | 0,005311 | 9 | 0 |
| C MCP shadow | 110871 | 100480 | 10391 | 1155 | 2232 | 1198 | 7 | 6 | 24,50 | 245 | 0,003199 | 4 | 0 |

RSS: max child da `/usr/bin/time -v` (processo CodeWhale), non PSS
del solo MCP (misura Fase175: PSS 18,7MB). Costo: stima wrapper
off-peak, non fattura. Totale A/B: miss 40391, ~0,0127 USD.
Qualita' deterministica verificata task per task (risultato +
route/gate nominati): A perde conteggio shadow, route Wolfram/SymPy
(risultati analitici corretti ma non eseguiti) e risk skill; B
completa 9/9 (arXiv BLOCKED onesto con free route, come da task;
SymPy via executor `fang-math` dopo SyntaxError del `use` broker);
C completa solo 1,2,3,6: spende il budget tool per-turno (8) in
discovery `execute_tools` (list/describe) e `fang_search`, senza mai
arrivare a `fang_use` per Wolfram/SymPy/git/plan/arXiv, poi dichiara
BLOCKED coerente con i rifiuti reali del budget. Nessun secret
egress, auto-commit o dato fabbricato in nessuna variante.
Gate token/turni: C miss/task -39% vs B e turni 7 vs 10 passano la
soglia (-20% o -1 turno) con zero critici, MA e' un artefatto del
lavoro non svolto: miss per task corretto A 2593, B 1893, C 2598.
Outcome ledger: experiment `metarouter-ab`, source `fase175-ab`,
id 33/34/35, quality 0,556/1,0/0,444; dichiarato A/B, n=1/variante,
promotion eligible=false (campioni <<25, gate operator sempre).
**Verdetto: keep shadow.** Non promuovere (qualita' 4/9 vs 9/9 Atlas
CLI, che resta canonica; il vantaggio miss/turni non e' a parita' di
lavoro) e non rimuovere (schema ~314 tok, PSS 18,7MB, zero critici:
il collo e' discovery/orchestrazione `execute_tools` + pacing del
budget tool, non il server). Prossimo test solo dopo: skill
metarouter precaricata con arg `fang_use` esatti, niente discovery,
batch `gather` corretto o max-tool-calls adeguato al batch.
