# Fase228 — Sync pubblico curato: licenze, htmx 0BSD, SBOM completo

Data: 2026-12-28. Decisione operator: sync curato, attribuzione htmx,
SBOM completo, gate operator prima di ogni pubblicazione.

## Correzioni in sorgente (pipeline, non edit a mano sul pubblico)

- **htmx**: unico vendored `src/fangbridge/webui/static/htmx.min.js`,
  versione 1.9.12 dal file. Licenza corretta **Zero-Clause BSD (0BSD)**:
  htmx è passato da BSD 2-Clause a 0BSD in 1.9.11, quindi l'attribuzione
  BSD-2 ipotizzata nell'inventario era stale. `THIRD_PARTY_NOTICES.md`
  nuovo con testo 0BSD e nota provenance; la frase falsa "does not
  vendor" è rimossa. Extra `python-telegram-bot` dichiarato LGPL-3.0
  (opt-in, mai vendored/bundled).
- **SBOM completo**: `scripts/generate_sbom.py` v2 genera componenti da
  runtime lock (vuoto, stdlib-only dichiarato), dev lock, extras
  pyproject (range, pin esatto dal dev lock quando presente), crate
  Cargo.lock, htmx vendored con hash e licenza, GitHub Actions pinnate a
  SHA, toolchain Lean. Licenze dichiarate solo dove verificate (htmx);
  le altre restano upstream, non inventate. Deterministico, `--check`
  in CI invariato.
- **Packaging**: `MANIFEST.in` include `THIRD_PARTY_NOTICES.md` e
  `sbom.json`; `rust-dbus-bridge/Cargo.toml` dichiara `license`.
  Nel candidato pubblico `THIRD_PARTY_NOTICES.md` entra anche in
  `license-files` della wheel (overlay Apache-2.0 operator).

## Pipeline sync curato (ripetibile)

Freeze HEAD privato dichiarato → export `git archive` → allowlist
Tier A/B → redazioni deterministiche con conteggi → doppio scan
(leak-scan full-tree + scanner indipendente pattern) → licenze/SBOM
rigenerati → test sullo snapshot esatto → manifest di sync con hash →
**gate operator** → solo dopo, push pubblico lineare e verifica fresh
clone/CI/secret-scanning. Mai: storia privata, segreti, pinning/rete,
ledger/outcome grezzi, saldi provider, skill terze, stato runtime.

Scelte ancora aperte al gate: outcome aggregati nei docs di fase
sincronizzati sì/no, nightly CI pubblica sì/no, docs diario integrali
o solo docs vivi + fasi recenti.
