# Fase 55 — low-RAM benchmark (2026-12-22)

## Obiettivo

Misurare il costo reale (peak RSS + wall-clock) dei comandi read-heavy usati
sul repository, su macchina `local-host`, senza installare nulla di nuovo.
Baseline per decidere se valga la pena introdurre strumenti terzi (rg/fd/
msgspec/tree-sitter).

## Metodo benchmark

- Metrica memoria: **VmHWM** (peak resident set size) letto da
  `/proc/<pid>/status` mentre il figlio è in esecuzione — non
  `resource.ru_maxrss`, che su figli piccoli over-reporta per le pagine
  copy-on-write ereditate dal fork del padre Python. Valori allineati a
  `/usr/bin/time -v`.
- Script: `scripts/fang-lowram-benchmark` (solo stdlib, nessuna dipendenza
  terza). Smoke offline: `tests/test_fase55_lowram.py`.

## Risultati

| Comando | RSS (peak VmHWM) | Wall-clock | Stato |
|---|---|---|---|
| jq | 3920 KB | 0.012 s | ok |
| python-json | 12016 KB | 0.074 s | ok |
| rg | — | — | assente |
| fd | — | — | assente |

- pytest: **3 pass** (`tests/test_fase55_lowram.py`).

## Decisioni (scarti / nessuna installazione)

- **rg / fd / msgspec / tree-sitter**: NON installati. Solo installazione
  reversibile da repository ufficiali, gate operator.
- **RTK**: confermato incompatibile — CPU `local-host` senza AVX (blocco già
  registrato in Fase 31). Nessuna build/installazione ritentata qui.
- **Nessuna installazione eseguita** in questa fase.

## Stato

- Docs fatti (`docs/75-fase55-lowram.md`), script e smoke test presenti.
- Commit pendente.
