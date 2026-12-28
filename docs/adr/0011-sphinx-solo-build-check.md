# 0011 — Sphinx solo build-check anti-rottura

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 §2.6, Fase 40

## Contesto

Config Sphinx di maggio 2026 in `docs/source/` (canonica) piu' una
duplicata stale in `docs/conf.py`+`docs/index.md`; `docs/_build/`
tracciato in git (40 file); build rotta: myst_parser assente su
local-host, toctree ADR verso 3 file inesistenti, autodoc senza
sys.path, 2 xref a file assenti (7 warning misurati in Fase 40).
Nessun lettore esterno dei docs HTML.

## Decisione

Sphinx resta solo **build-check** anti-rottura (link, toctree,
autodoc) in CI con `-W`: niente investimento in tema,
pubblicazione o riscrittura contenuti finche' non c'e' un lettore
esterno. Sorgente canonica `docs/source/`; duplicata stale
rimossa; `_build/` fuori da git. Toolchain pinnata in
requirements-dev (sphinx, myst-parser versioni verificate su local-host).

## Conseguenze

La rottura documentale diventa visibile in CI a costo quasi zero.
I contenuti legacy restano datati dove sono datati: il build-check
garantisce struttura, non verita' dei testi storici.

## Conferma / riapertura

Build locale Fase 40 verde con `-W` (venv /tmp, myst-parser
5.2.1, sphinx 8.2.3) e step CI equivalente. Riapertura:
pubblicazione docs o lettore esterno -> nuovo ADR.
