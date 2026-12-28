# Fase 36 — Boilerplate MCP: `mcp_common` stdlib + adozione a lotti

Data: 22 dicembre 2026, notte. Base: roadmap report 51 §2.10.1 e Fase 36,
Fase 33 commit `fcc3a2c`, Fase 32 `4aa369d`, Fase 34 `03297d0`,
Fase 35 `93a4ea5`. Repo `~/.deepseek` su local-host, master, working tree
pulito all'avvio (6 commit avanti su origin), sessione operator non
toccata (nessun profilo applicato, sequenza singola, RAM disponibile
~1,2 GB con swap alta). **Nessun push** (push solo a fine Fase 45,
repo privato da riverificare).

## 1. Analisi preliminare (evidenza, prima di toccare codice)

- `mcp-servers/fang_mcp_common.py` esisteva già (124 LOC): `serve()`
  dichiarativo usato da 2 file e `run_legacy_loop(handle)` usato da
  139 file. L'adozione storica era quindi solo il wrapper del loop:
  ogni server teneva il proprio `handle(req)` con tools/list letterale,
  dispatch tools/call ed errori copiati.
- Misura AST sui 79 server Python unici nei profili (23.935 LOC):
  `handle()` = **5.517 LOC** totali. 75/81 server unici in profilo
  importavano già `fang_mcp_common`; loop proprio solo nei 3 core
  pesanti (meta-router 2.221 LOC, llm-gateway 1.651, sys-core 859) e
  `fangbridge_embed_wasm` su `fangbridge_mcp_base.MCPBase` (55 LOC,
  4 importatori, fuori lotto: base diversa, da valutare a parte).
- Contratto profili (`scripts/fang-mcp-contract-test`, initialize +
  tools/list, segreti strippati): baseline **96/96** prima delle
  modifiche (somma profili core/coding/memoria/web/telefono/
  privilegiato/proattivo/nicchia/matematica/sperimentale).
- Pattern dei server leggeri: handle puro dispatch (tools/list +
  tools/call + -32601), funzioni di dominio che restituiscono dict.
  Convertibili senza toccare la logica. Bug trovati in lettura:
  `zero_cost` rispondeva con lo status anche a tool sconosciuti;
  `snapshot_list` leggeva `limit` da `params` invece che da
  `arguments`; arxiv dichiarava tipi schema `str`/`int` (non JSON
  Schema) con tutti i parametri required, e teneva un `handle()`
  morto di fallback (50 LOC).
- Server esclusi/non promossi non toccati; core pesanti non toccati
  (task: server promossi leggeri; meta-router/gateway hanno esigenze
  proprie, sys-core è core always-on: lotti futuri dedicati).

## 2. Implementazione (lotti reversibili, verifica per lotto)

### Lotto A — `fang_mcp_common` evoluto, retrocompatibile (124 → 266 LOC)

- `serve(name, version, handler, tools, timeout=None, aliases=None)`:
  TOOLS dichiarativi `(nome, descrizione, params[, required])`, params
  tipo stringa o dict schema (enum ecc.), `params=None` →
  `{"type": "object"}`, required sottoinsieme/`[]`/omesso (`None`);
  entry dict passthrough. Semantica storica 3-tupla = tutti required.
- Errori JSON-RPC uniformi: parse -32700 con id `null` (spec; prima
  id 0), invalid request -32600, unknown method -32601 con messaggio,
  unknown tool -32602. Errori tool (eccezione, timeout, dict con
  `error`) → result MCP `isError: true`, testo `{"error": ...}`
  compatibile con la convenzione storica. `ping` → `{}` in entrambe
  le API (prima -32601 nei legacy).
- Timeout per tools/call via SIGALRM/setitimer thread principale,
  eccezione `ToolTimeout(BaseException)` non ingoiabile da
  `except Exception` nel handler; timer preesistente ripristinato.
  Limite dichiarato: un subprocess del handler può sopravvivere.
- Flag CLI `--help`/`--version`/`--list-tools` prima del loop
  (ignoti ignorati); in `run_legacy_loop` attivi solo con `name` dato.
- `run_legacy_loop(handle, name=None, version, timeout=None)`: firma
  compatibile con i 139 importatori, timeout sulle sole tools/call.
- Verifica lotto A da solo: contratto **96/96**.

### Lotto B — web + nicchia (8 server)

`websearch` (alias storico `web_search`, timeout 60), `markitdown`
(120), `geocoding` (30), `arxiv` (60, handle morto rimosso, schema
`string`/`integer` e required veri), `ponytail` (60), `zero_cost`
(tool sconosciuto ora -32602, non più status), `tokenflux`,
`prompt_pruner` (120). Contratto web+nicchia+matematica **25/25**.

### Lotto C — coding + memoria + privilegiato (7 server)

`codebase_map` (120), `systemops` (30), `snapshot` (60, fix `limit`
da arguments, `main()` morto rimosso), `doc_converter` (120),
`wikillm` (30), `autonomy` (120), `export` (60).
Contratto core+coding+memoria+telefono+privilegiato+proattivo **71/71**.

### Test e documenti

- `tests/test_fase36_mcp_common.py` (9 test, stdlib): varianti
  build_tools_list, protocollo/errori/alias/isError via subprocess,
  parse/invalid, timeout non ingoiabile + server responsivo dopo
  timeout, flag CLI, legacy ping/delega/timeout. Aggiunto al subset
  CI coverage (`.github/workflows/ci.yml`).
- COESIONE, MATRICE-COERENZA, TEST_REGISTRY aggiornati; questo report
  in `docs/56-fase36-boilerplate-mcp.md`. Profili/config reali non
  modificati (stessi comandi e argomenti: nessuna config da allineare).

## 3. Misure e verifica

- **LOC duplicate**: `handle()` nei server in profilo 5.517 → 4.818
  (**-699**, gli handle dei 15 convertiti); LOC totali server in
  profilo 23.935 → 23.393 (-542). Server convertiti: 1.574 → 1.032
  LOC file (-34%); boilerplate handle 699 LOC sostituito da
  TOOLS+handler dichiarativi (gate roadmap -50% nei server adottati
  superato sul boilerplate: dispatch/schema/errori non più duplicati,
  resta solo la mappa tool→funzione). Diff totale 16 file
  +479/-879 (netto -400 incluso common cresciuto di 142 LOC con
  timeout/flag/errori). `serve()` 2 → 15 file, legacy 139 → 123.
- **Equivalenza**: tools/list prima/dopo su local-host identica per 14/15
  server; arxiv differisce solo per il fix schema dichiarato
  (`str`→`string`, `int`→`integer`, required sottoinsieme).
- **Contratto**: 96/96 baseline, 96/96 dopo lotto A, 25/25 lotto B,
  71/71 lotto C, **96/96 finale**.
- **Test**: Fase 36 **9 passed** (venv fangbridge, 1,5 s); fast suite
  CI **83 passed, 3 skipped** (baseline invariata). Smoke tools/call
  reali sicuri su local-host: tokenflux_compress, zero_cost_status,
  snapshot_list, wiki_list, sys_health, doc_detect.
- **Ruff** sui file modificati: pulito eccetto rilievi preesistenti
  non toccati (UP031 ×5 arxiv, C901/B008 codebase_map, B905
  prompt_pruner, E741 tokenflux). `py_compile` ok.

## 4. Blocchi, residui, rollback

- Nessun blocco. Residui dichiarati: (a) 64 server in profilo ancora
  su `run_legacy_loop` con handle proprio (4.818 LOC): prossimi lotti
  per profilo con lo stesso metodo, partendo dai leggeri coding/web;
  (b) core pesanti meta-router/llm-gateway/sys-core con loop proprio:
  lotto dedicato con analisi separata (streaming/notifiche da
  verificare), non in questa fase; (c) `fangbridge_mcp_base.MCPBase`
  (4 server) da assorbire o registrare come scarto; (d) timeout
  SIGALRM: subprocess figli non terminati, dichiarato in docstring.
- Rollback: per server `git checkout -- mcp-servers/<file>` (o backup
  `~/backups-fangbridge/fase36-20261222/`); common revertibile da
  solo (API retrocompatibile: i convertiti richiedono il nuovo
  common per timeout/alias, revertire insieme). Nessun dato
  persistente, nessun demone, nessun profilo toccato.
- Commit locale con scan segreti, nessun push (fine Fase 45).
