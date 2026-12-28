# Fase 46 — llama.cpp benchmark micro-task vs Ollama

Data: 22 dicembre 2026, notte. Base: roadmap report 51 (Fase 46:
"llama.cpp benchmark micro-task offline; batte Ollama
accuratezza/RAM/latenza, altrimenti scarto"), Fase 45 commit
`7bc047c` pushato su repo PRIVATE (checkpoint orchestratore).
Working tree pulito all'avvio, nessuna sessione CodeWhale pesante
(solo MCP analyst), Chrome di operator attivo: RAM disponibile
~245-313 MB, swap pieno (1.709/1.709 MB) durante tutta la fase.
Sequenza singola, `nice -n 10`, nessun download, nessun modello
pesante scaricato o caricato. **Nessun push in questa fase**
(commit locale, scan segreti; push solo con nuova approvazione).

## 1. Analisi preliminare (evidenza)

- **llama.cpp presente ma con trappola PATH**: pacchetti Debian
  `llama.cpp`/`llama.cpp-tools`/`libllama0` versione 8681+dfsg-1
  (`/usr/bin/llama-cli|llama-server|llama-bench`, backend CPU
  `libggml-cpu-sse42`: la CPU Pentium N4200 non ha AVX, coerente
  con il blocco RTK Fase 31). Però `/usr/local/bin/llama-cli`
  (build locale 19 mag 2026) precede in PATH ed è **rotto**:
  `libllama-common.so.0: cannot open shared object file`. Chi
  chiama `llama-cli` senza path ottiene un errore, non il runtime.
  Non rimosso in questa fase (file di sistema fuori repo,
  decisione operator); benchmark usa path espliciti `/usr/bin/...`.
  `llama_cpp` Python assente.
- **Modelli esistenti, zero download**: Ollama 0.24.0 (demone di
  sistema, idle RSS ~16 MB, nessun modello caricato) con
  `qwen2.5:0.5b` Q4_K_M 398 MB, `gemma3:1b` 815 MB,
  `tinyllama:1.1b` 637 MB + embedding `nomic-embed-text` 274 MB,
  `all-minilm` 45 MB. GGUF sciolto in repo (gitignored `models/`):
  `qwen2.5-1.5b-instruct-q4_k_m.gguf` 941 MB.
- **Confronto a stessi pesi possibile**: i blob GGUF di Ollama in
  `/usr/share/ollama/.ollama/models/blobs/` sono leggibili; il
  blob di `qwen2.5:0.5b` (380 MiB) è lo stesso file di pesi per
  entrambi i runtime. Questo elimina la confusione
  modello-vs-runtime: si misura il runtime, non il modello.
- **Vincolo RAM decisivo**: disponibile ~273-297 MB all'avvio
  benchmark contro 379,7 MiB richiesti da Ollama per il modello
  più piccolo. Il GGUF 1.5B (941 MB, ~3x la RAM disponibile, swap
  pieno) è **pesante per definizione in queste condizioni**: non
  caricato, blocco registrato (§4). Stima derivata (non misura):
  a parità di condizioni prompt ~1,6 tok/s per 0,5B implica
  >60 s/task per 1,5B.

## 2. Metodo (gate dichiarato prima)

Dataset `evals/llamacpp_microtasks.json`: 8 micro-task sintetici
authored-by-agent dichiarati (classificazione, estrazione x2,
aritmetica x2, codice, traduzione, logica), risposta breve
deterministica, temperatura 0, seed 42, ctx 512, max 12 token.
Runner stdlib `evals/llamacpp_benchmark.py` +
`scripts/fang-llamacpp-bench` (dry-run default; `--run` sequenziale,
timeout per task, server effimero localhost ucciso sempre, unload
Ollama sempre, stop al primo rifiuto memory-guard dichiarato).

Gate promozione (nel dataset, prima dei risultati): entrambi i
runtime eseguono 8/8; accuratezza llama >= 7/8 e >= Ollama;
latenza mediana warm <= 5 s/task e strettamente sotto Ollama;
RAM picco sotto il requisito Ollama. Altrimenti scarto runtime,
resta solo l'artefatto benchmark.

Esecuzione: prima Ollama (`/api/chat`), poi `llama-server`
effimero (2 thread, parallel 1) sugli stessi pesi; prima ancora
un probe freddo `llama-cli` singolo task.

## 3. Risultati (misurati)

### Ollama — 0/8 eseguiti, rifiuto memory-guard

Primo task, 1,52 s: HTTP 500
`model requires more system memory (379.7 MiB) than is available
(284.3 MiB)`. Ripetuto identico nel probe preliminare (278,0 MiB
disponibili). Task restanti non tentati: stessa causa dichiarata.
È un rifiuto protettivo, non un errore di accuratezza: Ollama
protegge la sessione di operator invece di thrashare. Ma in queste
condizioni reali il baseline **non è utilizzabile** per micro-task.

### llama.cpp — 8/8 eseguiti, 5/8 corretti, lento

Load server 10,2 s. RAM: RSS 138-160 MB, picco (VmHWM) 206 MB,
sotto i 379,7 MiB richiesti da Ollama (mmap con pagine
evictabili invece di requisito rigido). Prompt 1,53-1,77 tok/s,
generazione 0,74-1,11 tok/s.

| Task | Output | OK | Latenza s |
|---|---|---|---|
| sentiment | POSITIVO | si | 39,06 (freddo) |
| estrazione | Torino | si | 21,51 |
| aritmetica 17+25 | 32 | **no** | 16,93 |
| json eta | 30 | si | 16,99 |
| kaprekar 7641-1467 | 6174 | si | 18,49 |
| codice len | 3 | si | 14,29 |
| traduzione gatto | Gatto | **no** | 15,89 |
| logica sillogismo | No. | **no** | 24,49 |

Mediana warm (task 2-8): **16,99 s/task**; totale 167,7 s per
8 task brevi. Probe freddo `llama-cli` (4 thread): 48,2 s,
RSS max 252 MB, risposta corretta, 3.508 major page fault.
Accuratezza 5/8 = 0,625: il limite è il modello 0,5B (aritmetica,
traduzione, logica), non il runtime — a stessi pesi Ollama
darebbe risposte equivalenti se potesse caricarlo (derivato, non
misurato: Ollama non ha eseguito).

## 4. Verdetto e blocchi registrati

**Gate NON passato, nessuna integrazione runtime** (ADR 0015):
niente demone llama-server, niente server MCP, niente profilo,
niente trigger. llama.cpp "vince" solo sulla disponibilità sotto
pressione RAM (gira dove Ollama si rifiuta, picco 206 vs 380 MiB
richiesti), ma perde sui criteri che contano per un micro-task:
accuratezza 5/8 < 7/8 e latenza mediana 17 s >> 5 s. Un
classificatore/estrattore a 17 s/task e 62,5% non batte né le
regole deterministiche FangBridge né una chiamata API; promuoverlo
sarebbe un secondo runtime da mantenere senza beneficio dimostrato.

Blocchi/scarto in REGISTRO-SCARTI con condizioni di riattivazione:
riprova solo con RAM disponibile >= ~1 GB (Chrome chiuso/finestra
dedicata) eseguendo **entrambi** i runtime a stessi pesi sullo
stesso dataset/gate; oppure modello più capace che stia in RAM
con accuratezza >= 7/8 e mediana <= 5 s misurati su local-host. GGUF
1.5B presente ma non provato: 941 MB contro ~300 MB disponibili
e swap pieno. `/usr/local/bin/llama-cli` rotto in PATH: rimozione
o riparazione decisione operator (fuori repo).

## 5. Artefatti e verifica

- `evals/llamacpp_microtasks.json` (dataset+gate),
  `evals/llamacpp_benchmark.py` (runner stdlib, dry-run default),
  `scripts/fang-llamacpp-bench`, `tests/test_fase46_llamacpp.py`
  (5 test: dataset/gate, scoring, gate sui numeri reali Fase 46
  = non passato, gate passa solo se vince davvero, dry-run +
  nessuna wiring runtime in catalogo/profili).
- Registri: COESIONE, MATRICE-COERENZA, DECISIONS,
  REGISTRO-SCARTI, ROADMAP-INTEGRAZIONI-APPROVATE,
  esperimenti/README, TEST_REGISTRY, evals/README, ADR 0015 +
  indice, CI subset + test Fase 46.
- Rollback: revert commit; nessun demone/config/modello toccato
  (server effimero ucciso, Ollama scaricato, `/api/ps` vuoto a
  fine fase verificato).

## 6. Addendum: riprova a RAM libera (stessa notte, post-riavvio)

Durante la fase local-host e' stato riavviato (uptime azzerato, swap
5454 MB libero, RAM disponibile ~1.947 MB, Chrome assente): la
condizione di riattivazione "RAM >= ~1 GB, entrambi i runtime"
si e' presentata subito ed e' stata usata. Riprova completa con
lo stesso runner/dataset/gate (`scripts/fang-llamacpp-bench
--run`, stessi pesi):

| Runtime | Eseguiti | Corretti | Mediana warm s | Totale s | Note |
|---|---|---|---|---|---|
| Ollama qwen2.5:0.5b | 8/8 | 3/8 | 4,71 | 50,24 | primo task 14,66 s (load) |
| llama.cpp 2 thread | 8/8 | 5/8 | 10,28 | 106,85 | load 4,01 s, picco RSS 452 MB |
| llama.cpp 4 thread | 8/8 | 5/8 | 6,37 | 66,45 | controllo equita' thread |

Dettaglio Ollama: corretti sentiment/estrazione/json; sbagliati
aritmetica (32), kaprekar (9174), codice (4), traduzione
(Gatto), logica (No.). Stessi pesi, risposte diverse da llama.cpp
su kaprekar/codice: template/sampling dei runtime differiscono,
l'accuratezza resta dominata dal modello 0,5B in entrambi.
Caveat thread dichiarato: llama a 2 thread (protezione sessione)
contro default Ollama; il controllo a 4 thread riduce la mediana
a 6,37 s ma resta sopra Ollama (4,71 s) e sopra la soglia 5 s.

**Verdetto invariato e ora completo**: gate non passato su tutti
e tre i criteri (accuratezza 5/8 < 7/8, mediana 6,37-10,28 s
> 5 s, latenza non sotto Ollama). In condizioni critiche llama
gira dove Ollama si rifiuta ma a 17 s/task; a RAM libera Ollama
e' piu' veloce e llama piu' accurato ma entrambi sotto soglia
utilizzabile. Scarto runtime confermato (ADR 0015); riapertura
solo con modello piu' capace che misuri acc >= 7/8 e mediana
<= 5 s su local-host.
