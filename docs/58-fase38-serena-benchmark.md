# Fase 38 — Serena read-only benchmark vs codebase-memory

Data: 22 dicembre 2026, notte. Base: roadmap report 51, Fase 38
("Serena read-only benchmark vs codebase-memory; gate: batte
token/errori su 10–15 task o scarto registrato"), scheda
`serena-readonly` in `docs/esperimenti/README.md`. Repo `~/.deepseek`
su local-host, master `8d9cd98` (Fase 37), working tree pulito all'avvio,
8 commit avanti su origin, nessuna sessione CodeWhale attiva
(solo server MCP analyst residenti), RAM 3.420 MB totali,
~1.270 MB disponibili, swap 1.598/1.709 MB: sequenza singola.
**Nessun push** (push solo a fine Fase 45, repo privato da
riverificare). Esito: **Serena non installata, blocco registrato con
evidenza; baseline codebase-memory misurata su 14 task** con script
riproducibile `scripts/benchmark_codebase_memory.py`.

## 1. Analisi preliminare (evidenza, prima di toccare codice)

### Serena: assente, catena di installazione non leggera

- **Dimostrato su local-host**: nessun `serena`/`serena-agent`, nessun
  `~/.serena`, nessun `uv`/`uvx`/`pipx` in PATH, nessun pyright.
  Python di sistema 3.14.4, disco libero 43 GB (il disco non e'
  il vincolo; lo sono RAM e download).
- **Dimostrato da metadati PyPI** (`serena-agent` 2.1.0, 2026-10-19,
  https://pypi.org/project/serena-agent/2.1.0/): wheel 1,14 MB,
  `requires_python >=3.11,<3.15` (3.14.4 rientra), **32 dipendenze
  runtime pinnate esatte** (anthropic, cryptography, flask, mcp,
  pydantic, pygls, pystray, pywebview, tiktoken, ...). Su local-host ne
  sono presenti 11/32, a versioni diverse dai pin: un venv pulito le
  scaricherebbe quasi tutte. Somma wheel dirette misurata dai
  metadati PyPI: **12,1 MB, transitive escluse**.
- **Dimostrato da documentazione upstream**: installazione ufficiale
  `uv tool install -p 3.13 serena-agent` + `serena init`. Su local-host
  manca uv (wheel uv 0.14.0: 17,85 MB) e il pin `-p 3.13`
  scaricherebbe anche un CPython 3.13 standalone (dimensione non
  quantificata qui: ulteriore download). Usare il 3.14 di sistema
  devia dal percorso ufficiale.
- **Dimostrato da sorgente v2.1.0**
  (`src/solidlsp/language_servers/pyright_server.py`): il language
  server Python di default e' pyright 1.1.403 ottenuto via
  **provider uvx** al primo uso (wheel pyright: 5,68 MB, piu'
  processo node a runtime). Senza uv, anche il backend LSP Python
  e' bloccato, non solo l'installazione.
- Limite inferiore download verificato: uv 17,85 + serena 1,14 +
  dipendenze dirette 12,1 + pyright 5,68 = **~36,8 MB**, prima di
  transitive e CPython 3.13. Precedente di progetto: in Fase 34
  Promptfoo (36,5 MB unpacked, dipendenze pesanti, telemetria) fu
  **rinviato** su questa macchina con ~1 GB RAM libera. La catena
  Serena e' dello stesso ordine o superiore, con in piu' un
  processo LSP node su 557 file Python tracciati: RAM a runtime
  **non misurata** (ipotesi: centinaia di MB; da misurare solo in
  finestra dedicata), con swap gia' al 93%.

### Serena: condizioni di sicurezza necessarie (non default)

- **Dimostrato da documentazione**: da v2 l'interfaccia di default
  e' un **REPL** che esegue Python nel processo Serena; `read_only`
  e le esclusioni tool **non limitano** quel codice. Perimetro
  sicuro obbligato: interfaccia `tools` (`--agent-interface tools`
  o `agent_interface: tools`), mai REPL.
- `read_only: true` in `.serena/project.yml` rimuove editing,
  scrittura memorie e shell per quel progetto; resta che un
  `activation_command` di progetto verrebbe eseguito: va tenuto
  assente. Onboarding/memorie scrivono in `.serena/`: con read-only
  vanno verificati zero scritture nel repo sorgente.
- Dashboard web locale di default su `localhost:24282`, con
  apertura browser: da spegnere (`--enable-web-dashboard False`,
  `--open-web-dashboard False`). Reporting d'uso verso Oraios a
  ogni avvio: da spegnere con `SERENA_USAGE_REPORTING=false`.
- Conclusione analisi: profilo temporaneo read-only **configurabile
  in sicurezza sulla carta**, ma installazione non leggera e non
  presente; installarla ora violerebbe "niente download pesanti
  senza verifica" inteso come decisione operator su finestra/RAM, e
  il precedente Fase 34. Blocco registrato, riattivazione sotto.

### codebase-memory: presente, ma repo FangBridge non indicizzato

- **Dimostrato su local-host**: `codebase-memory-mcp` 0.9.0 in
  `~/.local/bin`, binario statico 270 MB (costo gia' sostenuto),
  abilitato in `mcp.json` (via `fang-mcp-run`) e profilo core.
  Cache esistente: solo progetto kaprekar (16 MB); `~/.deepseek`
  **non** era indicizzato.
- Via MCP stdio `serve` espone **8 tool** (index_repository,
  search_graph, query_graph, trace_path, get_code_snippet,
  get_graph_schema, get_architecture, search_code), meno dei 14
  dichiarati in `--help` CLI: niente delete/manage_adr/ingest via
  MCP. Residuo: `index_repository` resta esposto e scrive cache;
  valutare gate/esclusione in revisione Fase 48, non toccato qui.

## 2. Benchmark baseline codebase-memory (14 task)

Metodo equo e riproducibile, riusabile per Serena: export pulito
dei soli file tracciati a `8d9cd98` (`git archive`, 950 file,
557 Python, 12 MB) in `/tmp`, indice `mode fast`,
`persistence false` (zero scritture nel repo; cache fuori repo),
task via MCP stdio persistente (processo unico, come in sessione
CodeWhale), ground truth verificata con grep sullo stesso export.
Token stimati = byte risposta/4 (proxy dichiarato, non tokenizer).
Due run: byte identici, latenza totale 0,70 s e 0,61 s.

- Indicizzazione fast: **5,94 s, RSS picco 486 MB**, 8.880 nodi,
  42.681 archi, cache +20 MB. Dir escluse dall'indice: `.git`,
  `scripts`, `docs`, `skills`, `tasks`, `snapshots`, `data/...`
  (i task evitano `scripts/` per questo: limite dichiarato).
- Schema fisso per sessione: `tools/list` 8 tool, 11.626 byte,
  **~2.906 token stimati**; init 176 byte. Server residente dopo i
  task: **RSS 26 MB**.
- 14 task (definizione, ricerca NL, snippet, caller/callee,
  file per pattern, conteggio `shell=True`, architettura, classe,
  schema, query Cypher, simbolo inesistente, regex test, snippet
  con vicini): **13/14 corretti, 1 parziale, 0 errori/crash**.
  Parziale: file contenenti `fang_log` recall 8/10 file Python
  (mancano `webui/server.py`, `test_fase33`; inclusi ci.yml e
  pyproject, pertinenti). Vuoti puliti corretti per simbolo
  inesistente e per regex senza match reale in ground truth.
- Totale risposte: 66.342 byte, **~16.585 token stimati**, mediana
  task ~3.396 byte (~849 token), latenza mediana ~0,015 s/task.
  Architettura overview (27.186 byte) e schema (9.618) dominano:
  senza quei due, 12 task = 29.538 byte (~7.385 token).
- Confronto onesto con grep sullo stesso export: nome esatto
  `build_record` grep 1.412 byte contro search_graph 3.472
  (grep vince); file `fang_log` grep 4.047 contro 1.201;
  `shell=True` grep 19.239 contro compact 5.614 con conteggio
  esatto 127/127; file intero `fang_log.py` 8.464 contro snippet
  5.525. Il grafo vince su pattern larghi e relazioni
  (caller/callee in 2–3,5 KB, impossibili per grep), perde su
  lookup puntuale gia' noto.

Tabella per task (byte, token stimati, secondi, esito):

| Task | Tool | Byte | Tok~ | s | Esito |
|---|---|---:|---:|---:|---|
| 01 def build_record | search_graph | 3.472 | 868 | 0,013 | hit |
| 02 NL redaction | search_graph | 2.693 | 673 | 0,019 | hit |
| 03 snippet build_record | get_code_snippet | 5.525 | 1.381 | 0,008 | hit |
| 04 callers emit | trace_path | 3.565 | 891 | 0,003 | hit |
| 05 callees log_event | trace_path | 2.199 | 549 | 0,002 | hit |
| 06 files fang_log | search_code | 1.201 | 300 | 0,026 | parziale 8/10 |
| 07 shell=True | search_code | 5.614 | 1.403 | 0,021 | hit 127/127 |
| 08 architecture | get_architecture | 27.186 | 6.796 | 0,281 | hit |
| 09 class Logger | search_graph | 1.002 | 250 | 0,005 | hit |
| 10 schema | get_graph_schema | 9.618 | 2.404 | 0,272 | hit |
| 11 count Function | query_graph | 212 | 53 | 0,018 | hit 1.648 |
| 12 inesistente | search_graph | 358 | 89 | 0,005 | vuoto pulito |
| 13 regex test observer | search_code | 376 | 94 | 0,017 | vuoto corretto |
| 14 snippet Logger+vicini | get_code_snippet | 3.321 | 830 | 0,008 | hit |

## 3. Implementazione e verifica

- `scripts/benchmark_codebase_memory.py`: i 14 task fissi, soli
  tool read-only, argomenti `--project/--binary`, exit code da
  hit totali. `tests/test_fase38_serena_benchmark.py` (3 test:
  10–15 task, nessun tool di scrittura/REPL/shell, blocco e
  condizioni di sicurezza registrati in report/registro/scheda),
  aggiunto al subset CI.
- Documents reali aggiornati: scheda `serena-readonly` con esito,
  `docs/REGISTRO-SCARTI.md` Fase 38, `docs/COESIONE.md`,
  `docs/MATRICE-COERENZA.md`, questo report in `docs/`.
  Nessuna config/profilo CodeWhale toccata, nessun demone nuovo.
- Pulizia post-benchmark: export `/tmp` e progetto indice
  `fangbridge-fase38` rimossi (cache riportata allo stato
  precedente); repo sorgente mai scritto dal benchmark.
- Backup pre-modifica: `~/backups-fangbridge/fase38-20261222/`.
  Rollback: `git revert` del commit di fase; nessun dato migrato.

## 4. Blocchi, residui, riattivazione Serena

- **Blocco**: Serena assente e catena uv + CPython 3.13 ufficiale +
  32 dipendenze pinnate + pyright via uvx non leggera su local-host
  (RAM 3,4 GB, swap 93%); gate Fase 38 chiuso come "scarto
  registrato" con baseline misurata, non come promozione.
- Riattivazione (decisione operator, finestra dedicata o macchina
  esterna): installare uv, `uv tool install -p 3.13 serena-agent`
  (o deviazione dichiarata su 3.14 di sistema), profilo temporaneo
  con interfaccia tools mai REPL, `read_only: true`, niente
  `activation_command`, dashboard/reporting/memoria/shell off,
  stesso export e stessi 14 task tradotti in
  find_symbol/find_referencing_symbols/get_symbols_overview,
  misura RAM Serena+pyright e zero scritture nel repo; promuovi
  solo se batte ~849 token mediani/task e 13/14 corretti a
  latenza/RAM accettabili, altrimenti scarto definitivo.
- Residui: `index_repository` esposto via MCP core (gate da
  valutare Fase 48); indice fast esclude `scripts/docs/skills`
  (copertura da dichiarare quando si usa in sessione); recall
  file-pattern 8/10 da tenere presente; checkpoint Task Observer
  di fase da registrare lato orchestratore (subagenti solo report).
- Commit locale con scan segreti, nessun push (fine Fase 45).
