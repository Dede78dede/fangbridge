# Fase 40 — ADR leggeri + Sphinx build-check + SBOM/provenance L1

Data: 22 dicembre 2026, notte. Base: roadmap report 51 §2.5/§2.6/§4,
Fase 40 ("ADR leggeri da ora + Sphinx build-check CI +
SBOM/provenance L1 a tag; gate: build docs verde, SBOM
rigenerato"), decisioni D1-D3 e non-fare approvati da operator.
Repo `~/.deepseek` su local-host, master `6936fc6` (Fase 39), working
tree pulito all'avvio, 10 commit avanti su origin, nessuna
sessione CodeWhale interattiva (solo server MCP analyst
residenti), RAM 3.420 MB, ~1.260 MB disponibili, swap
1.621/1.709 MB: sequenza singola. **Nessun push** (push solo a
fine Fase 45, repo privato da riverificare). Esito: **gate
chiuso** — ADR 0005-0011 con indice, build Sphinx `-W` verde
zero warning, SBOM deterministico rigenerato + provenance L1
locale, CI aggiornata, subset 276 passed/3 skipped.

## 1. Analisi preliminare (evidenza)

- **ADR legacy incompleti**: `docs/source/adr/` maggio 2026 con
  solo adr-002 su file; 0001 inline nell'indice; 0003/0004 in
  toctree ma file mai scritti. DECISIONS.md (77 righe) registro
  storico/epistemico funzionante: non riscrivere la storia.
- **Sphinx rotto in 3 modi**: `myst_parser` assente su local-host
  (sphinx-build 8.2.3 presente, sistema PEP 668), sorgente
  duplicata stale `docs/conf.py`+`docs/index.md` (autodoc verso
  moduli inesistenti), `docs/_build/` tracciato in git (40 file).
  Build as-is con myst in venv /tmp: 7 warning (3 toctree ADR
  inesistenti, 2 autodoc senza sys.path, 2 xref a file assenti).
- **SBOM/provenance dichiarati ma inesistenti**: `sbom.json`
  tracciato vuoto (0 byte), `reports/sbom.json` fermo a maggio
  2026, `generate_sbom.sh` che installava pacchetti con pip a
  runtime, `cyclonedx-py` shim rotto senza modulo,
  `docs/sbom.md` che dichiarava SLSA Level 2 + attestazioni mai
  attive. `requirements.lock` invece reale (pin + hash).
- Toolchain test: shim pytest/ruff/cyclonedx in ~/.local/bin rotti
  per python3.14; suite eseguita con venv kaprekar1 + site-packages
  python3.13 in PYTHONPATH (hypothesis presente).

## 2. Implementazione

- **ADR** `docs/adr/` numerati da 0005 (continuita' legacy, niente
  numeri duplicati), template MADR minimo, indice README con
  stato reale legacy: 0005 processo/supersede, 0006 D1
  pulseengine prototipo fuori repo (Fase 47, soglia pre-dichiarata)
  + migrazione Rust no, 0007 D2 edges SQLite/RainEngine rinviato
  (Fase 43), 0008 D3 ono-sendai rinviata, 0009 non-fare chiusi
  formalmente (FIPS, SLSA 2/3+sigstore pubblico, PyPI, async
  merge, structlog big-bang, mypy strict globale, gateway HTTP
  senza client, auto-avvii, nuovi runtime, KG/RAG pesanti, SLM
  cervello), 0010 SBOM/provenance L1, 0011 Sphinx build-check.
  DECISIONS punta agli ADR e resta registro storico.
- **Sphinx**: sorgente canonica `docs/source/` (conf con sys.path
  src, versione 8.0.0 allineata a pyproject), toctree ADR ripulito
  con storia dichiarata, quick link a file reali, duplicata stale
  rimossa, `_build/` untracked + gitignore (file restano su
  disco), docstring `math_utils.cosine_similarity` corretta per
  RST (pipe non escapate emerse appena autodoc ha importato
  davvero). Pin `sphinx==8.2.3`, `myst-parser==5.2.1` in
  requirements-dev (versioni verificate su local-host; myst installato
  solo in venv /tmp ~1,9 MB, nessuna modifica di sistema) e step
  CI `python -m sphinx -W`.
- **SBOM/provenance**: `scripts/generate_sbom.py` stdlib-only
  deterministico da requirements.lock (8 componenti pin+hash
  SHA-256, purl, serialNumber derivato dal contenuto, niente
  timestamp/rete/installazioni), wrapper .sh senza pip,
  `sbom.json` canonico 28.397 byte, `reports/sbom.json` stale
  rimosso, `docs/provenance-l1.json` forma in-toto/SLSA v1
  (commit sorgente 6936fc6, builder locale, timestamp, hash di
  SBOM/requirements.lock/pyproject; **non firmata, niente
  sigstore/Rekor**), docs/sbom.md riscritto onesto, CI
  `generate_sbom.py --check`.
- Registri reali aggiornati: DECISIONS, COESIONE,
  MATRICE-COERENZA, REGISTRO-SCARTI, TEST_REGISTRY. Backup
  pre-modifica `~/backups-fangbridge/fase40-20261222/`. Rollback:
  `git revert` del commit; _build e file rimossi recuperabili da
  git/backup.

## 3. Verifica

- Build Sphinx locale `-W`: **verde, zero warning** (da 7 as-is),
  pagine adr/api generate con autodoc reale.
- `tests/test_fase40_adr_sphinx_sbom.py` 5 test stdlib: numerazione
  ADR unica/indice/campi, D1-D3/non-fare presenti, sorgente Sphinx
  unica e toctree validi, SBOM = lock e rigenerazione identica,
  provenance hash coerenti e niente claim SLSA L2. Aggiunto al
  subset CI.
- Subset CI completo 32 file (sequenza singola): **276 passed,
  3 skipped** (Fase 39: 267/7; differenza da ambiente con
  hypothesis presente, skip diventati pass). SBOM `--check` ok.
  Ruff non disponibile su local-host (shim assenti): py_compile ok,
  dichiarato.

## 4. Blocchi, residui

- Nessun blocco di fase. Residui dichiarati: contenuti docs
  legacy datati (build-check garantisce struttura, non verita'
  storica); provenance L1 e' registro interno non firmato, il
  commit registrato e' il sorgente pre-commit di fase;
  toolchain pytest/ruff di sistema da riparare in fase dedicata
  (shim ~/.local/bin rotti per python3.14, come cyclonedx-py).
- Checkpoint Task Observer di fase da registrare lato
  orchestratore (subagenti solo report).
- Commit locale con scan segreti, nessun push (fine Fase 45).
