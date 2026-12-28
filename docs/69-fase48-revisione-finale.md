# Fase 48 — Revisione registro scarti, metriche trigger/gateway, punto situazione

Data: 22 dicembre 2026, notte. Roadmap report 51 approvata da operator,
Fasi 32–47 + connessioni eseguite in sequenza singola. Base verificata
su local-host: repo `~/.deepseek`, master `b51b4fb` (connessioni), working
tree pulito all'avvio, origin `7bc047c` (Fase 45, push già fatto),
3 commit locali avanti (Fase 46, Fase 47, connessioni), remote senza
credenziale embedded nell'URL. **Nessun push in Fase 48** senza nuova
approvazione operator. Sessione operator: nessuna sessione CodeWhale attiva
rilevata (desktop attivo, load basso, RAM disponibile ~1,9 GB dopo
riavvio ~02:43); nessuna modifica a file utente in corso.

Metodo: analisi preliminare read-only (git, catalogo/profili/config,
registro/coesione/matrice/roadmap/trigger, log metriche aggregati senza
prompt/segreti, unit systemd user, `--status` connessioni), poi
correzioni documentali/config minime, test, scan segreti, commit locale.

---

## 1. Punto situazione FangBridge

- **Architettura invariata**: CodeWhale unica interfaccia, FangBridge
  backend governato, core MCP 7 in `mcp.json` (Engram, codebase-memory,
  sys-core, llm-gateway, fangbridge-meta-router, fangbridge-diag,
  fangbridge-contract), profili opt-in, trigger meta-router, gate L1,
  segreti least-privilege (`.env` è symlink alla fonte unica fuori repo,
  `config.toml` versionato con `api_key` vuota).
- **Catalogo reale**: 119 server — 77 active, 31 excluded, 8 experimental
  (roma, mixture, mcp-base, hcm, ollama-stream, lean, ortools,
  memory-edges), 3 deprecated (unified-gateway, unified-memory,
  metaorch). Profili: 99 slot / 84 server unici (core 7, coding 24,
  matematica 6, memoria 7, web 8, nicchia 14, privilegiato 19,
  proattivo 12, telefono 2, sperimentale 0). Gli active in profilo sono
  in gran parte `disabled` in catalogo: è il modello opt-in, non un
  guasto. Anomalia corretta in Fase 48: i 2 deprecated unified-gateway
  e metaorch avevano `enabled=true`, ora disabilitati come da registro.
  Lean/ortools sono in profilo matematica ma experimental/disabled:
  coerente con backend assente/B&B stdlib, dichiarato nei trigger.
- **Demoni/timer reali**: Engram HTTP e fangbridge-idle running,
  fang-connessioni.timer scattato all'avvio (catena ok, vedi §4).
  Restano attivi 11 timer legacy FangBridge (cache-warmer, hands,
  health, jules-scheduler, log-analyzer, provider-health,
  quota-optimizer, rule-learner, self-healing, sentinel, vacuum):
  più di quanto suggerisca «solo Engram+idle» (quello vale per i
  demoni). Non spenti in Fase 48: decisione operator (§6).
- **Qualità**: subset CI 40 file 325 passed/5 skipped a connessioni;
  coverage branch subset 21,78% con gate anti-regressione 19,5;
  mypy strict lotto 1 core; contratto profili verde nelle fasi.
  Suite completa resta quella Fase 29/30 (non rieseguita in Fase 48:
  revisione, non cambio runtime; subset CI Fase 48: 41 file, 328 passed/7 skipped).

## 2. Revisione scarti/blocchi Fasi 32–47 + connessioni

Registro `docs/REGISTRO-SCARTI.md` era completo per Fasi 32, 34, 38–47.
Lacune trovate e colmate in Fase 48: Fase 31 RTK/Context7, residui
Fasi 33/35/36/37, connessioni, e la stessa Fase 48. Sintesi per fase
(evidenza nei report 52–68):

| Fase | Esito | Scarto/blocco registrato |
|---|---|---|
| 33 memoria | FTS5 trigger, cache embedding persistente, log incrementale | residuo log_analyzer legge tutto; embedding hash resta percorso reale |
| 32 SymPy/Z3 | profilo matematica attivo, parser AST | `sympify` libero scartato per sempre |
| 34 Promptfoo/Bubblewrap | eval locale 35/35, sandbox opt-in, fix gate rm | Promptfoo installato rinviato (36,5 MB+telemetria); regex rm scartata |
| 35 coverage/mypy | branch 21,78% gate 19,5, strict core 13 moduli | 80% feticcio e strict globale non-fare |
| 36 mcp_common | 15 server adottati, contratto verde | 64 server in profilo non adottati: residuo a lotti |
| 37 observer/log | skill+script+fang_log, canarino segreti ok | checkpoint fasi successive mai registrati (§5) |
| 38 Serena | baseline codebase-memory 14 task misurata | Serena rinviata (catena ≥36,8 MB, sicurezza non default) |
| 39 Lean | MCP minimo read-only, trigger potential | toolchain rinviata (~496 MB), gate build/run/search chiusi |
| 40 ADR/Sphinx/SBOM | ADR 0005–0011, build-check, SBOM+provenance L1 | non-fare chiusi ADR 0009; cyclonedx-py rotto sostituito |
| 41 OTel | export JSONL schema GenAI off-by-default | SDK/collector scartati per ora, allowlist-only |
| 42 marimo/OR-Tools | notebook .py + B&B stdlib esatto | installazioni rinviate; modelli CP arbitrari scartati |
| 43 edges | prototipo read-only su copia, DB live intatto | gate NON superato (recall@5 0,90 < FTS5 0,95): promozione rinviata |
| 44 DSPy trigger | equivalente stdlib offline | DSPy rinviato; candidato NB non promosso (1 critico D) |
| 45 RAG Kaprekar | FTS5+simboli, recall@5 0,9667, trigger retrieval | vettori/sqlite-vec non adottati; corpus chat escluso |
| 46 llama.cpp | benchmark stessi pesi, anche post-riavvio RAM libera | runtime SCARTATO (gate acc/latenza non passato, ADR 0015) |
| 47 pulseengine | prototipo Rust fuori repo, gate avvio/RAM superato | wiring/promozione NON adottata: decisione operator (§6) |
| connessioni | script+timer+icona, trigger D, gate ask, catena reale ok | BT Redmi timeout non fatale; autostart fuori gate per decisione operator |
| 31 RTK/Context7 | — | RTK CPU senza AVX/build pesante; Context7 chiave assente |

Non-fare confermati senza riapertura (ADR 0008/0009): migrazione Rust
totale, FIPS, SLSA 2/3, sigstore/Rekor pubblico, PyPI, merge async
processi MCP, structlog big-bang, mypy strict globale, gateway HTTP
senza client, WebUI/OpenFang/consciousness auto-avviati, nuovi runtime
agente, KG/RAG vettoriali pesanti, SLM locale cervello, ono-sendai TUI.
Nessuna eliminazione definitiva eseguita: 31 excluded, 57 file legacy
fuori catalogo e skills terze archiviate restano alla decisione operator.

## 3. Metriche trigger: proposte sì, outcome no

Log reali aggregati (nessun prompt nei log proposte):

- **Proposte**: 50 righe (21–22 dicembre), 47 con categoria
  (A 23, B 6, C 8, D 4, E 6), stati promoted 33 / fallback 11 /
  potential 3, confidenza mediana 0,85 (min 0,35, max 0,99).
  Profili: proattivo 11 (tutti fallback), coding 9, web 6, memoria 6,
  nicchia 6, privilegiato 5, matematica 5. Server più proposti:
  fangbridge-diag 17, fangbridge-epistemic 16, fangbridge-sympy 6.
  Lettura: il fallback diag+epistemic è il percorso più frequente
  (11/47 = 23%): o i prompt reali sono spesso generici, o i pattern
  specifici coprono poco dell'uso reale — senza outcome non si distingue.
- **Outcome**: `logs/proactive-outcomes.jsonl` **mai esistito**. Il
  meta-router dichiara che accettazione/esito li registra il chiamante;
  nessun chiamante lo ha mai fatto. Accettazione, utilità e falsi
  positivi D sono quindi **non misurabili retroattivamente**; anche il
  gate Fase 44 (dataset reale) resta bloccato da questo, non dal modello.
- **Correzione Fase 48**: nuovo `scripts/fang-proactive-outcome`
  (accepted/rejected/used/error + server/profilo/categoria/latency,
  mai prompt, log 0600) e `fang-proactive-metrics` esteso che dichiara
  outcome 0/file assente invece di tacere. Adozione nel workflow
  CodeWhale (registrare a ogni proposta seguita/rifiutata) è decisione
  operator: senza, tra 2 settimane saremo allo stesso punto.

## 4. Metriche gateway/router e gate

- **Gateway/router**: 49 eventi, ok 49/49. fang_propose 23 (mediana
  0,9 ms), llm_gateway_call 14 (mediana 1,8 s, max 10,5 s; provider
  cloudflare/pollinations/deepseek/phi4/gemini 4/4/2/2/2),
  llm_gateway_status 9 (mediana 483 ms). Però `tokens` e `cost` sono
  sempre 0 e `model` sempre null: **strumentazione incompleta**, non
  costo zero dimostrato. Tenere entrambi gateway+router resta
  sostenibile (latenze trigger trascurabili, nessuna failure), ma la
  decisione «keep both» del check 4 gennaio 2027 va presa su uso reale
  CodeWhale, non su questi 49 eventi in gran parte di test.
- **Gate L1/negazione**: audit 76 eventi (deny 43, ask 31, allow 2;
  L1 62, L3 remoto 14), inclusi ask connessioni/tailscale/shizuku e
  deny distruttivi di test. Nessun bypass rilevato nei log.
- **Connessioni post-riavvio**: `--status` ok — USB/ADB presente,
  Shizuku già attivo, tethering USB connesso (default metrica 100,
  Wi-Fi 600), Bluetooth acceso Pad connesso, KDE Connect entrambi
  associati, Redmi raggiungibile. Il timer ha fatto il suo lavoro al
  riavvio reale, non solo nel test Fase connessioni. Nota 03:30:
  USB/ADB/tethering risultano poi assenti e la connessione Tailscale
  e' caduta a tratti (fallback Wi-Fi): cavo/telefono intermittenti,
  da verificare fisicamente; lo script riporta correttamente lo stato.

## 5. Checkpoint Task Observer

Log observer: **1 checkpoint** (Fase 37), 3 osservazioni azionabili,
0 proposte, 0 decisioni. Lo script calcola ratio 0,5 e gate 30%
«superato», ma con n=1 è **non valutabile**: i checkpoint Fasi 38–47
e connessioni non sono mai stati registrati. Il meccanismo è sano
(nessuna auto-modifica, subagenti solo report), la disciplina d'uso no.
In Fase 48 il subagente non può registrare il checkpoint (regola
`--actor subagent` respinto): lo registra l'orchestratore dopo verifica,
insieme a eventuali checkpoint arretrati sintetici. Revisione proposta:
dopo 4 settimane o 10 checkpoint; se ancora vuoto, rimuovere
skill+script come scarto registrato.

## 6. Decisioni necessarie di operator

1. **Push**: 4 commit locali dopo Fase 48 (46, 47, connessioni, 48) su
   repo privato da riverificare, o attesa ulteriore?
2. **pulseengine**: promuovere con porting di un tool reale read-only
   (allineamento errori -32602, secondo toolchain) o archiviare il
   prototipo fuori repo come esperimento chiuso?
3. **RTK/Context7**: build RTK fuori local-host / chiave Context7 nella fonte
   segreti, oppure chiusura definitiva registrata?
4. **Installazioni rinviate** (Promptfoo, Serena, Lean, marimo,
   OR-Tools, DSPy): finestra dedicata con priorità dichiarata, macchina
   esterna, o chiusura? Su local-host così com'è restano tutte bloccate.
5. **Edges AgenticMemory**: fornire query reali con rilevanza dichiarata
   (o corpus ripulito) per il gate, o chiudere il prototipo?
6. **Outcome trigger**: adottare `fang-proactive-outcome` nel workflow
   CodeWhale da ora (condizione per trigger appreso/shadow e per il
   check metriche 4 gennaio 2027)?
7. **Observer**: checkpoint a fine fase dall'orchestratore come regola,
   con revisione/rimozione se inutilizzato?
8. **Timer legacy**: mantenere, assottigliare o spegnere gli 11 timer
   (hands/self-healing/quota-optimizer richiamano componenti scartati)?
9. **Legacy**: 31 excluded + 57 file fuori catalogo + skills terze
   archiviate — eliminazione definitiva, archivio permanente o revisione
   voce per voce?
10. **Sicurezza/chiusure**: rotazione chiavi `.env` in history privata e
    token DSHBox se valido, revoca sudo temporaneo `muse`, rimozione
    `/usr/local/bin/llama-cli` rotto, report ExampleISP tramite intestatario.

## 7. Roadmap prossima proposta

- **Fase 49 (uso reale, 2 settimane)**: outcome trigger + checkpoint
  observer registrati in uso CodeWhale reale; strumentazione gateway
  tokens/model completata o dichiarata rinunciata; check metriche
  4 gennaio 2027 con dati veri (accettazione proposte, fallback rate,
  gateway ok/latenza/costo).
- **Fase 50 (finestra dedicata, solo su decisione 4)**: una sola
  installazione rinviata alla volta con gate già dichiarato
  (priorità suggerita: Lean se serve prova formale, altrimenti nessuna).
- **Fase 51 (solo su decisione 5)**: edges su query reali operator.
- **Fase 52 (solo su decisione 2)**: porting pulseengine di un tool.
- Manutenzione opportunistica: mcp_common lotti successivi, mypy strict
  lotto 2 sui moduli toccati, log_analyzer incrementale se il timer resta.
- Nessun nuovo demone/runtime senza evidenza: principi invariati.

## 8. Artefatti Fase 48 e verifica

- Registro scarti completato (Fasi 31/33/35/36/37, connessioni, 48);
  roadmap integrazioni, TRIGGER-META-ROUTER, COESIONE,
  MATRICE-COERENZA, DECISIONS aggiornati; questo report docs/69.
- Catalogo (runtime gitignored, fix locale non nel commit): flag deprecated unified-gateway/metaorch corretti a disabled.
- `scripts/fang-proactive-outcome` nuovo + `fang-proactive-metrics`
  esteso (outcome espliciti), verificati su log reali (proposte 50,
  outcome 0 dichiarato) e in test con log temporanei.
- Test `tests/test_fase48_revisione.py` (5 passed) aggiunto a subset CI
  e TEST_REGISTRY; subset CI 41 file in sequenza singola nice:
  328 passed, 7 skipped. Caduta connessione Tailscale transitoria
  durante la verifica, rientrata senza modifiche perse.
- Scan segreti sui file toccati prima del commit; commit **locale**,
  nessun push. Rollback: revert del commit Fase 48 (solo documenti,
  flag catalogo e due script metriche; nessun runtime toccato).
