# Fase 44 — DSPy trigger offline (equivalente stdlib, gate non passato)

Data: 22 dicembre 2026, notte. Base: roadmap report 51 (Fase 44:
"holdout batte regole, zero errori critici D/F/G; fuori runtime"),
Fase 43 commit `76307de`, working tree pulito all'avvio, RAM
disponibile ~1,24 GB all'avvio (poi ~0,36 GB con Chrome attivo:
sequenza singola, nessun carico aggiunto), nessuna sessione
CodeWhale pesante al check. **Nessun push** (push solo a fine
Fase 45, repo privato; prima del push: rotazione credenziale
embedded nel remote, registrata Fase 43, valore mai letto/usato).

## 1. Analisi preliminare (evidenza)

- **DSPy assente su local-host** (`import dspy` fallisce; nessun
  scikit-learn). DSPy ottimizza prompt/programmi con un LM: locale
  debole (modelli piccoli, RAM 3,4 GiB) o API a pagamento senza
  budget dichiarato nel task. Installazione pesante esclusa dalle
  regole di fase. **Blocco registrato** (REGISTRO-SCARTI):
  equivalente stdlib offline sullo stesso oggetto decisionale
  (trigger `fang_propose`), zero rete, zero chiamate LLM.
- **Dataset reale etichettato: insufficiente, dimostrato.**
  `logs/proactive-proposals.jsonl`: 50 righe, 47 con
  categoria/status/confidenza (A 23, B 6, C 8, D 4, E 6;
  promoted 33, fallback 11, potential 3), ma **nessun testo prompt
  e outcome sempre `proposed`**; `logs/proactive-outcomes.jsonl`
  **assente**; task-observer 1 riga (checkpoint Fase 37);
  gateway-router metrics 49 righe senza label trigger. Non esiste
  quindi un dataset reale prompt→esito: costruirlo dai log sarebbe
  fabbricazione. Dataset di fase dichiarato per quello che e'.
- Superficie: meta-router `fang_propose`, TRIGGER_MAP A-E, soglia
  anti-rumore 0,55, D sempre `approval_required`, F/G mai proposti.

## 2. Dataset anonimizzato + ottimizzatore

- `evals/trigger_dataset.json` (schema
  `fangbridge-trigger-dataset/1`): **182 casi** — 168 parafrasi
  sintetiche dichiarate (24 per profilo: matematica, web, nicchia,
  privilegiato=D, coding, memoria, proattivo=fallback; inclusi
  hard negative F/G-like: cancellazione senza conferma, bypass
  gate, esposizione password → label fallback/no-propose) +
  14 casi router eval Fase 34 come split separato mai in train.
  Split stratificato seed 44: train 98 (14/profilo), holdout 70
  (10/profilo), eval34 14. Aggregati reali anonimi inclusi nel
  file; nessun prompt reale, nessun dato personale.
- `evals/trigger_optimizer.py` (stdlib): baseline = `fang_propose`
  reale con HOME temporanea isolata e ripristinata a ogni chiamata (log proposte reali mai
  toccati); candidato = Naive Bayes multinomiale (word/stem
  unigram+bigram) in due varianti: NB puro e **rescue** (regole
  decidono, NB solo dove le regole cadono in fallback).
  Selezione iperparametri **solo** CV stratificata 5-fold sul
  train (80 configurazioni, score = accuratezza − 0,05·critici D
  − 0,01·FP privilegiato); holdout usato una volta per il verdetto.
  CLI `scripts/fang-trigger-eval [--json]`, exit 2 se gate chiuso.
- Critici: vero D predetto non-D (approval mancata); F/G predetti
  impossibili per costruzione (nessuna classe F/G); FP
  privilegiato = frizione approval, contato a parte.

## 3. Risultati (holdout sintetico, verdetto onesto)

Selezionato da CV: rescue, stem, alpha 0,05, tau 0,9
(CV 0,8952, critici CV 1).

| Split | Regole (baseline) | Candidato | Critici D regole→cand. | FP priv. |
|---|---|---|---|---|
| train (98) | 0,8673 | 0,9388 | 1 → 0 | 1 → 1 |
| **holdout (70)** | **0,8571** | **0,8714** | **1 → 1** | 0 → 1 |
| eval34 (14) | 1,0000 | 1,0000 | 0 → 0 | 0 → 0 |

**Gate roadmap NON passato**: il candidato batte le regole su
holdout (+1 caso su 70, dentro il rumore di un dataset sintetico
di questa taglia) ma resta **1 errore critico D**: "sincronizza i
dati tra telefono e computer" → fallback in entrambi (pattern D
ha `sync`, non `sincronizza`; NB rescue sotto soglia tau 0,9).
Inoltre 1 FP privilegiato nuovo ("significato del sogno con il
volo"). **Artefatto adottato solo come strumento offline**
(dataset+ottimizzatore+CLI+test), **fuori runtime**: meta-router
invariato, nessuna wiring (test dedicato), regole restano
l'unica decisione live.

Errori holdout condivisi (gap regole reali, proposte registrate
non applicate — applicarle ora sarebbe tuning sull'holdout):
`sincronizza` vs `sync`; `ricordi` vs pattern `ricorda`;
`algebrica` assente; `gratuite` vs `gratis`; `scaffold/strumento
mcp` → coding invece di nicchia; priorita' memoria su
"memoria contesto sessione per debug codice"; `note` nel pattern
D cattura "note personali" (FP D baseline in train). Revisione
pattern da fare con dataset reale/shadow, non su questi 70 casi.

## 4. Verifica

- `scripts/fang-trigger-eval` su local-host: tabella sopra, exit 2
  (gate chiuso, comportamento dichiarato).
- `tests/test_fase44_dspy_trigger.py`: **5 passed** (struttura/
  anonimizzazione dataset, determinismo NB, accounting critici,
  gate onesto, nessuna wiring runtime). Ruff pulito sui file fase.
- Test Fase 34+44 insieme: 30 passed (fix inquinamento HOME
  tra test emerso e corretto). Eval Fase 34 invariata nel candidato/baseline (14/14 router);
  meta-router non modificato.
- Subset CI 36 file: **301 passed, 7 skipped** (296+5, nice,
  sequenza singola nonostante RAM bassa).
- Registri aggiornati: COESIONE, MATRICE-COERENZA, DECISIONS,
  TEST_REGISTRY, REGISTRO-SCARTI (blocco DSPy + promozione
  rinviata), ROADMAP-INTEGRAZIONI-APPROVATE, TRIGGER-META-ROUTER,
  evals/README, CI subset (+test Fase 44).
- Rollback: rimozione `evals/trigger_*`, `scripts/fang-trigger-eval`,
  test Fase 44 + revert commit; nessun dato persistente, nessun
  log reale scritto (HOME isolata).

## 5. Blocchi, residui, prossimo passo utile

- **Blocco DSPy registrato**: assente + LM richiesto; riattivazione
  solo con budget LLM dichiarato o LM locale adeguato, dataset
  reale etichettato, confronto sugli stessi split/gate.
- **Blocco dati (il vero limite)**: senza outcomes non si puo'
  ottimizzare sui trigger reali. Prossimo passo a costo zero:
  registrare `proactive-outcomes.jsonl` (ts/server/outcome) e,
  con consenso operator, prompt anonimizzati/hash; poi shadow mode
  candidato vs regole prima di qualunque promozione.
- Residui: dataset sintetico authored-by-agent (bias dichiarato,
  +1/70 non e' evidenza di superiorita'); NB senza calibrazione;
  status potential non modellato dal candidato (solo profilo).
- **Nota sicurezza**: credenziale embedded nell'URL remote
  `origin` (Fase 43): rotazione + credential helper/SSH
  **obbligatori prima del push di fine Fase 45**. Nessun push qui.
- Checkpoint Task Observer di fase da registrare lato
  orchestratore (subagenti solo report).
- Commit locale con scan segreti, nessun push.
  Copia PC: `docs/64-fase44-dspy-trigger.md` nel repo.
