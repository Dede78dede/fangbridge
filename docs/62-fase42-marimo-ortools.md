# Fase 42 — marimo + OR-Tools opt-in (2026-12-22)

Roadmap report 51 approvata da operator; fasi fino a 41 in commit
`cb30863`; push solo a fine Fase 45. Analisi preliminare, poi
implementazione reversibile, verifica e commit locale con scan
segreti. Nessun push.

## 1. Analisi preliminare (evidenza)

- Git pulito a `cb30863` (Fase 41), branch master; nessuna sessione
  CodeWhale interattiva attiva (solo 2 MCP analyst leggeri + idle
  detector); RAM 3.420 MiB totali, ~1.248 MiB disponibili, swap
  1.624/1.709 MiB: lavoro in sequenza singola, niente download
  pesanti senza verifica.
- `marimo` e `ortools` **assenti** su local-host (find_spec False; assenti
  anche pandas/protobuf/absl, starlette/uvicorn/pyzmq/narwhals/
  msgspec/jedi; presenti numpy/click/psutil).
- Dimensioni verificate su PyPI (2026-12-22): marimo 0.26.1 wheel
  py3-none-any **38,6 MB** + ~17 dipendenze runtime; ortools
  9.15.6755 wheel cp314 manylinux x86_64 **29,8 MB** + pandas/
  numpy>=2/protobuf/absl-py/immutabledict. Entrambi oltre la soglia
  dei precedenti rinviati (Promptfoo Fase 34 ~36,5 MB, Serena 38
  >=36,8 MB, Lean 39 ~0,5 GB) su questa RAM.
- Decisione (ADR 0013): **non installare**; extra opt-in pinnati in
  pyproject (`notebook`, `ortools`, mai runtime, fuori da
  requirements.lock/SBOM) + artefatti stdlib reali e verificabili.
  Backup pre-modifica `~/backups-fangbridge/fase42-20261222/`.

## 2. Implementazione

- **Notebook reattivo** `notebooks/kaprekar_marimo.py` (.py
  rimovibile): celle parametri (`width`/`start`) → core
  (step/orbit/classify) → orbita → classificazione esaustiva con
  stato epistemico. Con marimo: `marimo edit` (bind localhost, AI
  esterna off, da scheda); senza marimo: fallback script stdlib
  dichiarato che esegue le stesse celle in ordine (non e'
  reattivita', mai spacciata per tale).
- **Ottimizzazione discreta** `src/fangbridge/utils/discrete_opt.py`
  (schema `fangbridge.discrete-opt/1`): selezione binaria tipizzata
  sotto capacita' (knapsack, caso reale: server/feature sotto budget
  RAM/token), niente modelli/codice arbitrari. Backend stdlib
  branch-and-bound esatto (bound frazionario in razionali esatti,
  max 64 item) sempre attivo; path CP-SAT OR-Tools usato solo se
  importabile (`max_time_in_seconds` dal timeout dichiarato,
  `num_search_workers=1` per la RAM). Contratto: `backend`,
  `status`, `bound`, `gap_abs`, `gap_rel`, `elapsed_s`, `timeout_s`
  sempre dichiarati; `optimal` solo con prova (gap 0); timeout/
  limite nodi = `feasible_*` con gap esplicito; `solver=cpsat`
  senza backend = `backend_unavailable` tipizzato; `auto` dichiara
  il backend che ha risolto davvero.
- **Profilo opt-in reale**: MCP `fangbridge-ortools` (2 tool:
  `ortools_status`, `discrete_optimize`) experimental nel profilo
  matematica runtime (5 server; catalogo 117, entry disabled),
  trigger meta-router A potential 0,80 (ottimizzazione discreta/
  knapsack/cp-sat/or-tools), CLI `scripts/fang-discrete-opt`
  (JSON in/out, `--status`, exit 3 se backend assente).
- Registri/config reali aggiornati: ADR 0013 + indice, COESIONE,
  MATRICE-COERENZA, REGISTRO-SCARTI (blocchi marimo/OR-Tools con
  evidenza e riattivazione), DECISIONS, TEST_REGISTRY, TRIGGER,
  scheda esperimenti `otel-marimo-ortools`, CI subset (+test42),
  test Fase32 aggiornato al nuovo set profilo, provenance L1
  rigenerata (hash pyproject cambiato; SBOM invariato, 8 componenti).
- Rollback: `git revert` del commit di fase + rimozione entry
  profilo/catalogo runtime (backup in fase42-20261222); notebook e
  solver sono file nuovi rimovibili, nessun dato migrato.

## 3. Verifica

- `tests/test_fase42_marimo_ortools.py` **9 test**: ottimo stdlib =
  brute force su 30 istanze seeded (n=14), gap dichiarato su limite
  nodi (mai optimal), validazione/bound input, CP-SAT assente onesto
  + auto fallback dichiarato, mapping CP-SAT via mock (status/bound/
  workers=1/timeout), struttura celle marimo + fallback script,
  MCP/CLI, extra opt-in non-runtime, coerenza profilo/catalogo/
  trigger/registro.
- Uso reale notebook (fallback stdlib su local-host): width 4 start 3524 →
  orbita fino a 6174; classificazione esaustiva width 4: attrattore
  6174 bacino **9990/10000**, 0000 bacino 10, passi massimi **7**.
  Width 5: due cicli 4 (bacini 48480 e 48320), ciclo 2 (3190), zero
  (10), passi massimi 6. Esaustivo dimostrato per la width dichiarata.
- Smoke solver/CLI/MCP stdio: selezione ottima provata gap 0;
  `solver=cpsat` → `backend_unavailable` exit 3. Contract profilo
  matematica **5/5** (ortools 2 tool).
- Ruff file di fase pulito. Subset CI completo (34 file, sequenza
  singola): vedi TEST_REGISTRY Fase 42.

## 4. Blocchi, residui, note

- **Blocco registrato**: installazione marimo e OR-Tools su local-host
  rinviata (evidenza sopra, REGISTRO-SCARTI Fase 42). Riattivazione:
  finestra dedicata/macchina esterna, misura RAM/tempo, marimo edit
  localhost AI off su Kaprekar reale; CP-SAT su problema reale
  >64 item o multi-vincolo che il B&B non chiude, confronto gap/
  tempo vs baseline stdlib; promozione solo su evidenza (ADR 0013).
- Residui dichiarati: notebook non reattivo senza marimo; solver
  stdlib solo knapsack singolo vincolo max 64 item (non
  modellazione CP generale, per design); path CP-SAT verificato
  solo via mock, non con OR-Tools reale.
- **Nota sicurezza (azione registrata)**: l'URL del remote `origin`
  contiene una credenziale embedded in chiaro nella config git
  locale (Fase 41; valore non letto, non riportato, non usato oltre
  git locale). **Azione obbligatoria prima del push di fine Fase
  45: rotazione della credenziale e passaggio a credential
  helper/SSH.** Nessun push in questa fase.
- Checkpoint Task Observer di fase da registrare lato orchestratore
  (subagenti solo report).
- Commit locale con scan segreti, nessun push (fine Fase 45).
