# 0013 — marimo/OR-Tools opt-in rinviati su local-host, artefatti stdlib verificabili

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 (Fase 42), approvata da operator

## Contesto

Fase 42 prevedeva notebook reattivi marimo (.py, Kaprekar) e
ottimizzazione discreta OR-Tools CP-SAT con gap/timeout dichiarati,
profilo opt-in. Su local-host (RAM 3,4 GiB, swap quasi pieno) entrambi
sono assenti e pesanti: marimo 0.26.1 wheel ~38,6 MB + ~17
dipendenze runtime (starlette/uvicorn/pyzmq/narwhals/msgspec...);
ortools 9.15.6755 wheel cp314 ~29,8 MB + pandas/numpy/protobuf/absl.
Precedenti coerenti: Promptfoo (Fase 34), Serena (38), Lean (39)
rinviati a ~37 MB o oltre senza finestra dedicata.

## Decisione

**Non installare** marimo ne' OR-Tools su local-host in questa fase.
Extra opt-in dichiarati in `pyproject.toml` (`notebook`, `ortools`,
mai dipendenze runtime, fuori da requirements.lock/SBOM) per
installazione futura consapevole. Artefatti stdlib reali e
verificabili subito:

- `notebooks/kaprekar_marimo.py`: notebook marimo reattivo .py
  (celle parametri/core/orbita/classificazione esaustiva); senza
  marimo gira come script stdlib con fallback dichiarato (celle in
  ordine, nessuna finta reattivita').
- `src/fangbridge/utils/discrete_opt.py` + MCP `fangbridge-ortools`
  (profilo matematica experimental) + CLI `scripts/fang-discrete-opt`:
  schema tipizzato ristretto (selezione binaria sotto capacita',
  niente modelli/codice arbitrari), branch-and-bound stdlib esatto
  sempre disponibile, path CP-SAT usato solo se `ortools` e'
  importabile (`num_search_workers=1`). Backend/status/bound/gap
  sempre dichiarati; `optimal` solo con prova; `solver=cpsat` senza
  backend = `backend_unavailable` tipizzato.

## Conseguenze

Uso reale immediato (Kaprekar esaustivo, ottimizzazione esatta con
gap) a costo RAM zero finche' non chiamato; nessuna piattaforma
nuova da mantenere. Limiti dichiarati: notebook non reattivo senza
marimo; solver stdlib max 64 item e solo knapsack singolo vincolo,
non modellazione CP generale.

## Conferma / riapertura

Test `tests/test_fase42_marimo_ortools.py` (ottimo vs brute force,
gap su limite nodi, CP-SAT assente onesto + mapping via mock,
notebook fallback, coerenza profilo/trigger/registro). Riapertura
installazione: finestra dedicata o macchina esterna, misura
RAM/tempo reali (marimo edit localhost AI off; CP-SAT su problema
reale >64 item o multi-vincolo che batta il B&B), promozione solo
su evidenza, con ADR che supersede questo.
