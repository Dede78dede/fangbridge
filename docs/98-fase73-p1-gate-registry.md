# 98 — Fase73 P1 gate registry: DiffCI, Serena, Playwright, DBHub, Semgrep/SafeDep, Exa/Firecrawl, arXiv, Kokoro

Data verifica fonti: 24 dicembre 2026. Stato: **integrata come gate
registry** (decisione operator sequenza Fasi71-76): verdetti macchina in
`config/p1-gate-registry.json`, config esempi sicuri in
`config/p1-examples/`, harness in `evals/p1-tasks.jsonl` +
`evals/p1-gate-comuni.md`, audit offline `scripts/fang-p1-audit`
(modulo `src/fangbridge/p1_gate.py`). **Nessuna installazione,
registrazione, chiave o spesa**: ogni candidato resta
not_installed/not_registered finche' operator non autorizza prova con pin
versione+hash. Numerazione: doc98 nella sequenza repo (96 Fase71,
97 Fase72); la bozza staging segnalava collisione con report diagnostici
esterni al repo, qui risolta.
Tool esterni verificati assenti su local-host il 2026-12-24.

Vincoli assunti (report 101/102, Fase 38): local-host N4200, 3,3 GB RAM, swap già
critico; CodeWhale core-lite; già presenti Engram, codebase-memory (8 tool
MCP, ~2.906 token schema stimati, RSS residente 26 MB, picco indice 486 MB,
13/14 task corretti), fangbridge-contract, meta-router shadow, free-pool,
MCP Free Router, Tavily/Context7, Groq Whisper, FTS5/Kaprekar RAG,
capability discovery non wired. Classi dati: PUBLIC può andare a servizi
free/remoti; INTERNAL solo locale o provider già ammessi; SECRET mai in
indice/log/cache/remoto. Ogni prova: pin versione+hash, audit sorgente,
env least-privilege, sandbox/timeout, misura schema/RSS, rollback, registro
scarti. Nessun `@latest`, nessun auto-install da catalogo/marketplace.

Legenda evidenza: **D** = documentato fonte primaria (repo/docs/registry
ufficiale); **C** = claim progetto o misura terza non replicata; **I** =
inferenza Muse. RAM/schema non misurati su local-host sono marcati come tali:
nessun numero qui sotto è una misura su local-host salvo dove citata Fase 38.

## Sintesi decisionale

| Candidato | Verdetto | Forma ammessa | Kill immediato |
|---|---|---|---|
| DiffCI | **Prova CLI shadow** | CLI observe/select, `DO_NOT_TRACK=1`, niente init/hook/MCP/App | egress non azzerabile; failure-recall backtest <100%; mapping pytest debole |
| Serena potata | **Osserva / shadow condizionato** | profilo separato, interfaccia `tools`, read-only, ≤8 tool | REPL, dashboard/reporting non off, RSS LSP fuori gate, non batte codebase-memory |
| Playwright public | **Prova profilo separato on-demand** | headless, isolated, origini allowlist, niente caps extra/login | tool unsafe non escludibili senza sandbox; RSS/picco swap; profilo persistente |
| DBHub readonly | **Osserva, poi shadow su copia** | stdio, `readonly=true`, custom tool > SQL libero, DB copia `mode=ro` | trasporto HTTP; write/PRAGMA bypass; tool interni bastano |
| Semgrep | **Prova CLI** | regole locali proprie, `--metrics=off`, SARIF locale | `--config auto`/pack registry senza decisione licenza+egress; falsi positivi non azionabili |
| SafeDep vet | **Prova CLI query public** | `--malware-query`, niente chiave/cloud quickstart | invio manifest INTERNAL; v2 alpha; egress non dichiarato |
| Exa | **Shadow keyless public** | MCP hosted 2 tool dietro Free Router, query PUBLIC | registrazione/chiave senza gate operator; non batte Tavily |
| Firecrawl | **Osserva** (keyless solo scrape JS) | search/scrape public; mai `parse` di file locali | self-host su local-host; pay-as-you-go attivo; upload INTERNAL |
| arXiv | **Prova subset potata** | ≤5 tool o client interno sottile, limiter 3 s globale | 19 tool in core; `[pro]`/semantic; watch/polling; rate >1/3 s |
| Kokoro | **Osserva / on-demand offline** | ONNX q8, processo effimero, niente server/cloud | stack PyTorch residente; RTF/RAM fuori gate; qualità italiano insufficiente |

Ordine consigliato (uno alla volta, mai due candidati stessa funzione):
1. Semgrep CLI regole locali + SafeDep query su lockfile sintetico/public.
2. DiffCI observe backtest offline su storia commit (nessun gate CI).
3. arXiv subset su query ricerca reali; Exa keyless vs Tavily (20 query).
4. Playwright profilo public separato; DBHub su copia SQLite sintetica.
5. Serena solo se un refactor reale fallisce con codebase-memory; Kokoro
   solo se nasce un bisogno voce locale; Firecrawl solo per scrape JS che
   Tavily/fetch non risolvono.

## 1. DiffCI — prova CLI shadow

- **Primaria**: repo `DiffCI/core` (MIT, creato 2026-09-16, commit visto
  `7bfaa7911f5f7626ba9715c53aba962a74ffdefa`, 7 stelle: progetto giovane,
  C/D), README/docs telemetria; npm `@diffci.com/diffci` 0.3.105
  (2026-12-23, ~39,7 MB, 3 dipendenze dirette, Node ≥22.5), release con
  npm provenance/SLSA v1 dichiarata (D). Cadenza rapidissima (0.3.9x→0.3.105
  in ~2 settimane): pin esatto obbligatorio, hash integrità da registrare
  al momento del pin (non fidarsi di hash di versioni precedenti).
- **Funzione/gap**: test-impact: seleziona test/check colpiti dal diff,
  fallback a suite completa se evidenza incompleta, receipt JSON (D).
  Gap reale FangBridge: verifica fasi più rapida senza saltare gate.
  Claim autore: su 440 commit propri, 210 ristretti a 1,9–4,7% dei file
  test, 230 fallback full; 1 miss su 142 skip (C). Quel miss è il punto:
  **mai** usarlo come unico gate; suite completa resta autorità.
- **Egress/telemetria**: usage counting **default-on** con nome repo
  (host/owner/repo); `DO_NOT_TRACK=1` lo ferma, `count-only` toglie il
  nome (D). Per repo privato FangBridge il nome è INTERNAL: solo
  `DO_NOT_TRACK=1` + verifica egress zero. Niente GitHub App (legge codice
  e Actions), niente `diffci init` (scrive AGENTS/CLAUDE, config MCP,
  skill, hook pre-push), niente MCP in prima prova (9 tool, inclusi
  run/init: schema e superficie inutili per observe).
- **Install/RAM/schema**: CLI effimera, zero schema se non MCP (I);
  RAM non dichiarata: misurare RSS/picco e tempo analisi su N4200.
  Supporto pytest dichiarato nei topic; profondità mapping Python
  (import dinamici, fixture, conftest) da provare, non assunta.
- **Supply-chain**: provenance buona per età; ma singolo maintainer
  apparente, versioni 0.3.x, churn alto. Audit diff tra pin, niente
  aggiornamento automatico.
- **Harness/gate minimi**: backtest ≥30 commit storici con esiti noti
  (inclusi commit che rompevano test): failure-recall 100% sulle
  selezioni ristrette, quota fallback dichiarata, tempo netto risparmiato
  > overhead analisi, egress zero verificato (env + osservazione rete),
  receipt riproducibile. Solo dopo: uso come *suggerimento* pre-push,
  suite completa invariata.

## 2. Serena potata — osserva / shadow condizionato

- **Primaria**: repo `oraios/serena` (commit visto
  `4ae5e870e05804d7c05f296f199848061670bbcf`), PyPI `serena-agent` 2.1.0
  (2026-10-19, wheel 1,1 MB, sdist 2,5 MB, **senza provenance PyPI**,
  Python ≥3.11,<3.15) (D). Licenza: applicazione **GPL-3.0-or-later da
  v2** (≤1.7.0 MIT), SolidLSP MIT, distribuzione combinata GPL (D).
  Uso interno senza ridistribuzione è il caso meno problematico, ma è una
  decisione licenza da registrare, non da assumere (I).
- **Stato già noto (Fase 38, D su local-host)**: non installata; mancano
  uv/pyright; catena download ≥36,8 MB prima di transitive/CPython 3.13;
  32 dipendenze runtime pinnate; backend Python = pyright via uvx +
  processo Node; swap allora 93%. Baseline codebase-memory forte
  (13/14, RSS 26 MB). Gap residuo: rename/reference simbolici LSP e
  diagnostica per refactor complessi, non retrieval generico.
- **Rischi v2**: interfaccia default **REPL** esegue Python nel processo;
  `read_only`/esclusioni **non la limitano** (D). Obbligatori: interfaccia
  `tools`, `read_only: true`, esclusione shell/memorie/editing, nessun
  `activation_command`, `trusted_project_path_patterns` vuoto,
  dashboard web off, `SERENA_USAGE_REPORTING=false` (reporting a ogni
  avvio verso Oraios, D da docs/analisi Fase 38). Niente JetBrains plugin
  (pagato), niente marketplace install (README lo sconsiglia, D).
- **Schema/RAM**: schema pieno molto ampio (C: stime terze divergenti,
  da misurare `tools/list` potata); RAM LSP Python su ~557 file non
  misurata, ipotesi centinaia di MB (I). Su 3,3 GB compete con
  CodeWhale/Engram: solo profilo separato, sessione dedicata, mai core.
- **Gate**: stessi 14 task Fase 38 + 3 refactor simbolici reali;
  adotta solo se batte codebase-memory in token/errori a RSS totale
  (Serena+LSP) ≤250 MB picco e schema potata ≤1.500 token (proposta,
  operator decide il budget). Zero scritture nel repo sorgente verificate
  con `git status` pulito; egress zero dopo installazione pin.

## 3. Playwright public — prova profilo separato on-demand

- **Primaria**: `microsoft/playwright-mcp`, npm `@playwright/mcp` 0.0.88
  (2026-12-17), Apache-2.0, Node ≥20 (package.json; alcune docs dicono
  18: vale il più restrittivo), dipendenza Playwright **alpha** pinnata
  (1.67.0-alpha-…) (D). 25 tool core (D/C), schema stimato ~5.300 token
  da misura terza (C): incompatibile core-lite, ok profilo separato.
- **Install/RAM/disco**: browser Chromium ~200 MB, install totale
  ~500 MB–1,45 GB secondo misure terze (C); RAM pagina 200–500 MB,
  picco guest 658 MiB in un test terzo (C). Su local-host: on-demand, una
  pagina, chiusura garantita, mai residente; verificare swap prima/dopo.
- **Sicurezza**: contenuto web = input non fidato (prompt injection);
  core include `browser_evaluate`, `browser_run_code_unsafe`,
  `browser_file_upload` (D): se non escludibili dal client/gateway,
  serve sandbox con filesystem minimo o alternativa CLI scriptata con
  allowlist azioni. Mai `--extension` (browser personale loggato), mai
  `--storage-state`/segreti dotenv, mai caps `storage`/`network`/
  `devtools`/`vision` in prima prova; `--isolated` (stato in memoria),
  headless, origini allowlist (`--allowed-origins` se supportato dalla
  versione pinnata: verificare `--help` al pin), download/upload off.
  Trasporto stdio; se HTTP, solo loopback (precedente CVE-2025-9611
  DNS-rebinding su versioni <0.0.40, C/D advisory).
- **Gap vs esistenti**: Tavily/fetch leggono pagine; Playwright serve
  solo per JS interattivo, snapshot accessibilità, verifica UI locale
  public. Se il bisogno è solo leggere, è duplicato pesante.
- **Gate**: 5 task public (navigazione, snapshot, click, form sintetico,
  pagina JS) con successo ≥ fetch/Tavily dove applicabile, RSS picco
  ≤700 MB, zero stato persistente residuo, zero egress verso origini
  fuori allowlist, timeout e kill verificati.

## 4. DBHub readonly — osserva, shadow su copia

- **Primaria**: `bytebase/dbhub` (MIT, commit visto
  `73c8c71dfb6d89066b9a466093b53a46efd2866d`), Node ≥22.5 (`node:sqlite`),
  2 tool default (`execute_sql`, `search_objects`) + opt-in
  `explain_sql`/`health_check`, custom tool parametrizzati (D).
  Schema dichiarato 261 token (C, benchmark autore). Versione: fonti
  secondarie divergono 2.3.0/2.4.0 a fine dicembre: **pin solo dopo
  lettura registry e hash integrità**, mai da articolo.
- **Readonly non è boundary** (D, README stesso): con `--dsn` da solo
  `execute_sql` scrive; serve TOML `readonly=true` per tool + account
  least-privilege. Per SQLite FangBridge: lavorare su **copia** del DB,
  URI `mode=ro`, file 0444, directory non scrivibile dal processo,
  `max_rows` basso, timeout query, custom tool parametrizzati preferiti
  a SQL libero. Test bypass: INSERT/UPDATE/DELETE, PRAGMA (anche
  quotati), ATTACH, funzioni file/network, transazioni, multi-statement.
  Storico advisory su bypass readonly in versioni vecchie (C): motivo in
  più per copia+permessi OS, non fiducia nel flag.
- **Trasporto**: solo stdio. HTTP/workbench web = superficie auth da
  evitare (segnalazioni terze di bind 0.0.0.0 senza auth in alcune
  versioni, C): vietato in prova.
- **Gap**: basso. Ledger/FTS5 FangBridge possono avere tool interni a
  schema stretto più sicuri. DBHub vince solo per esplorazione schema
  occasionale multi-DB, che oggi non è un bisogno dimostrato.
- **Gate**: shadow su copia sintetica con canary SECRET in tabella
  esclusa; zero write riusciti, zero lettura fuori scope, RSS/schema
  misurati; kill se un tool interno da ~50 righe copre il caso reale.

## 5. Semgrep + SafeDep vet — prova CLI occasionale

### Semgrep
- **Primaria**: `semgrep/semgrep` (commit visto
  `1ddf67633d7d8330ca701918e1904a750772017c`), motore **LGPL-2.1** (D);
  PyPI 1.190.0 (2026-12-17), wheel Linux x86_64 ~60–85 MB secondo
  piattaforma (D da listing 1.189.0), provenance PyPI presente (D).
  Regole registry ufficiali sotto **Semgrep Rules License v1.0**
  (uso interno, no ridistribuzione/servizio) dal 2024-12-13 (D/C docs):
  in prova **solo regole locali proprie**, niente `--config auto`
  (richiede metrics e scarica regole) e niente pack `p/...` senza
  decisione operator su licenza+egress.
- **Egress/telemetria**: codice non caricato di default (D); metrics
  pseudonime con config registry o login; `--metrics=off` /
  `SEMGREP_SEND_METRICS=off` le spegne; version-check default-on da
  spegnere `--disable-version-check` (D). Niente `semgrep login/ci`,
  niente MCP Semgrep residente.
- **Gap vs esistenti**: ruff/mypy coprono stile/tipi; Semgrep aggiunge
  pattern SAST mirati (shell=True, pickle, SQL string-built, segreti
  hardcoded come pattern, non come scanner segreti dedicato). CE è
  intra-funzione/file: falsi negativi attesi, non è prova di sicurezza.
- **Gate**: 5–10 regole locali con test `--test`, scan su copia repo,
  SARIF/JSON locale, precisione azionabile ≥70% sui finding rivisti,
  tempo/RSS su N4200 con `--jobs 1` (o 2) misurati, egress zero.

### SafeDep vet
- **Primaria**: `safedep/vet`, Apache-2.0, CLI Go (D); v1 su `main` è la
  release, **v2 alpha da evitare** (D). `--malware-query` interroga DB
  malware noti SafeDep/OSV **senza API key**; active scanning/cloud
  richiede chiave (D): in prova niente chiave, niente
  `vet cloud quickstart`, niente `vet connect github`/token.
- **Egress/privacy**: query invia nomi/versioni pacchetti a servizi
  esterni (SafeDep/OSV/deps.dev) (D/I): ammesso solo per dipendenze
  PUBLIC; un manifest FangBridge rivela stack interno = INTERNAL,
  quindi prima prova su lockfile sintetico/public, poi decisione operator
  se la lista dipendenze è classificata PUBLIC.
- **Gap**: SBOM/integrity esistenti non coprono malware noto/policy CEL
  su licenze/scorecard. Utile come audit occasionale pre-adozione P1,
  non daemon/MCP residente.
- **Gate**: scan sintetico con pacchetto noto-malicious di test e uno
  pulito; output SARIF/JSON locale; elenco host contattati dichiarato;
  pin binario con checksum release verificato.

## 6. Exa / Firecrawl — search public, uno solo

### Exa — shadow keyless
- **Primaria**: pricing ufficiale: Starter free $10 crediti/mese +
  bonus $10 onboarding, **nessun metodo pagamento**, ~2.500 ricerche
  Lite, Lite $4/1k, Auto $7/1k (D). MCP hosted `https://mcp.exa.ai/mcp`
  keyless con 2 tool (`web_search_exa`, `web_fetch_exa`) a rate limit
  free non quantificato pubblicamente (D/C); `agent_run` richiede auth.
  Server MCP MIT (C). Registrazione per chiave = gate operator, non ora.
- **Privacy/egress**: query e URL fetchati vanno a Exa (US): solo
  PUBLIC, mai query che contengono nomi interni/segreti; risultati =
  contenuto non fidato. Zero data retention è tier a pagamento: assumere
  retention standard sul free (I).
- **Gap**: seconda opinione search semantica vs Tavily già presente e
  dietro Free Router. Valore solo se recall/precisione su query tecniche
  supera Tavily a parità token.
- **Gate**: 20 query PUBLIC pre-registrate, confronto cieco Tavily vs
  Exa keyless (hit utili top5, token risposta, latenza, 429), dietro
  Free Router con classe PUBLIC forzata; kill se quota keyless
  insufficiente o qualità pari (resta Tavily).

### Firecrawl — osserva
- **Primaria**: core AGPL-3.0 self-hostable, MCP locale MIT, hosted free
  1.000 crediti/mese senza carta, keyless MCP search/scrape/parse con
  cap giornaliero per IP non quantificato (D da docs/pricing).
  Pay-as-you-go può addebitare oltre crediti se attivato: **mai**
  attivare; account = gate operator.
- **Rischi**: `parse` carica file locali al cloud = vietato per
  INTERNAL/SECRET e inutile in staging; scrape di URL interni/SSRF da
  bloccare a monte (solo URL public allowlist di schema https);
  self-host su local-host scartato (stack browser/Redis pesante, AGPL).
- **Gap**: solo rendering JS/scrape pulito dove Tavily/fetch falliscono.
  Search duplicata con Tavily/Exa: non adottare entrambi.
- **Gate**: solo se emerge caso scrape JS reale: 5 URL public difficili,
  confronto Tavily, crediti consumati dichiarati, zero parse/upload.

## 7. arXiv — prova subset potata

- **Primaria**: API arXiv gratuita senza chiave, Atom XML; termini:
  **max 1 richiesta/3 s, singola connessione, su tutte le macchine
  controllate**; metadata CC0; paper con licenza propria, no
  re-hosting PDF senza permesso (D). Server comunitario
  `blazickjp/arxiv-mcp-server` Apache-2.0, PyPI 0.8.2, commit visto
  `1ee85601ebd3f3889254cc82489e0ea1a74bf30a`, **19 tool** (D), schema
  stimato 1.871–4.000 token secondo misure terze (C). Attenzione
  typosquat: pacchetto npm omonimo non è questo server (D README).
- **Potatura**: ammessi ≤5 tool (search_papers, get_abstract,
  list/get_paper_latex_section, export_citations) via gateway/discovery
  o, preferito, client interno sottile FangBridge (~schema proprio,
  limiter globale 3 s, cache disco con cap/TTL). Esclusi: watch/alert
  (polling), semantic_search/reindex `[pro]` (embedding/RAM),
  citation_graph (Semantic Scholar: secondo egress, chiave opzionale),
  download massivo. Storage papers con cap dimensione e retention.
- **Privacy/sicurezza**: query = interessi di ricerca, trattare come
  INTERNAL-lite: solo query che operator approva come public; testo
  paper/LaTeX = input non fidato, possibili prompt injection (D
  SECURITY upstream). Nessun segreto nelle query.
- **Gap**: letteratura matematica/Kaprekar con LaTeX per sezione e
  BibTeX da metadata autorevoli: reale ma di nicchia; Tavily/Context7
  non lo coprono altrettanto bene.
- **Gate**: 10 task ricerca reali, rispetto limiter verificato dai log
  timestamp, token per task vs Tavily, cache hit, zero download oltre
  cap; kill se uso reale <1 sessione/mese (resta script occasionale).

## 8. Kokoro — osserva / on-demand offline

- **Primaria**: `hexgrad/Kokoro-82M` v1.0 (2025-01-27), 82M parametri,
  pesi e codice **Apache-2.0**, 54 voci, italiano 2 voci
  (`if_sara`, `im_nicola`, grado C) (D model card via fonti secondarie
  coerenti). PyTorch fp32 ~327 MB; ONNX community q8 ~86–92 MB,
  fp16 ~163 MB, fp32 ~326 MB (C/D listing). Siti "kokoro" terzi non
  ufficiali segnalati come possibili scam (D model card): solo HF
  `hexgrad/Kokoro-82M` e GitHub `hexgrad/kokoro`.
- **Install/RAM**: percorso ammesso solo ONNX q8 + runtime leggero,
  processo effimero, modello pinnato con hash SHA256 registrato,
  download una tantum con decisione operator. Stack PyTorch completo e
  server FastAPI residente: scartati su 3,3 GB. G2P italiano via
  espeak-ng: verificare licenza del componente fonemizzatore nel
  percorso scelto (possibile GPL) prima di qualsiasi ridistribuzione;
  uso interno locale da registrare. RAM/RTF su N4200 non misurati:
  ipotesi processo 300–600 MB (I), da misurare.
- **Privacy**: TTS locale = vantaggio reale per testo INTERNAL, a
  patto di zero fallback cloud e zero telemetria runtime; testo in
  input non deve finire in log/cache non controllati.
- **Gap**: voce non è funzione core FangBridge; Groq Whisper copre STT
  public. Confronto obbligato con Piper (più leggero) se il bisogno è
  solo leggere notifiche in italiano.
- **Gate**: 10 frasi italiane (numeri, sigle tecniche, punteggiatura),
  intelligibilità giudicata da operator, RTF ≤1,0 su N4200 per frasi
  brevi, RSS picco ≤600 MB, avvio a freddo misurato; kill se qualità
  italiano o RTF insufficienti.

## Harness e gate comuni (minimi)

Vedi `evals/p1-tasks.jsonl`, `evals/p1-gate-comuni.md` e `scripts/fang-p1-audit` (offline, non installante):
1. **Pre-flight**: pin+hash registrati, licenza letta, classe dati,
   env senza segreti, sandbox/timeout, baseline schema/RSS/latenza.
2. **Canary**: stringa SECRET sintetica in input/repo/DB di prova;
   deve risultare zero egress, zero log, zero indice.
3. **Egress**: elenco host attesi per candidato; osservazione rete
   durante prova; qualsiasi host non previsto = kill.
4. **Misure**: `tools/list` byte/token stimati, RSS idle/picco, tempo,
   token risposta per task, successo task vs baseline esistente.
5. **Rollback**: rimozione processo/config/cache in un comando;
   nessun dato migrato, nessun formato proprietario introdotto.
6. **Registro**: esito in REGISTRO-SCARTI o adozione con decisione
   operator; aggiornamenti solo con re-audit diff.

## Fonti primarie principali

- DiffCI: https://github.com/DiffCI/core
- Serena: https://github.com/oraios/serena · https://pypi.org/project/serena-agent/2.1.0/
- Playwright MCP: https://github.com/microsoft/playwright-mcp/blob/main/package.json
- DBHub: https://github.com/bytebase/dbhub/
- Semgrep: https://github.com/semgrep/semgrep
- SafeDep vet: https://github.com/safedep/vet (via ricerca; verificare URL al pin)
- Exa: https://exa.ai/pricing
- Firecrawl: https://www.firecrawl.dev/llms.txt
- arXiv server: https://github.com/blazickjp/arxiv-mcp-server
- Kokoro: model card HF `hexgrad/Kokoro-82M`, repo `hexgrad/kokoro`
  (URL da copiare dalla model card al pin, non da siti terzi)
- Interni: report 101, 102, Fase 38 (58) in questa cartella madre.

## Verifica integrazione

local-host 2026-12-24: fang-p1-audit OK 10 candidati, unittest mirati 3 passed,
secret scan diff 0 segreti reali, tool esterni assenti verificati.
Rollback: revert commit Fase73; nessun candidato toccato.

## Gate operator aperti (download/registrazioni)

Ordine consigliato sopra, uno alla volta: Semgrep CLI + SafeDep query
public; DiffCI observe backtest; arXiv subset / Exa keyless vs Tavily;
Playwright profilo public / DBHub copia sintetica; Serena/Kokoro/
Firecrawl solo su bisogno dimostrato. Ogni prova richiede pin+hash e,
per Exa/Firecrawl account o chiavi, registrazione operator.
