# Fase223 — Piano219 B: CI nightly a lotti, coverage ratchet, test-select

Data: 2026-12-28.

## Stato manifest

359 test classificati, 120 in CI (gate e/o coverage), 239 fuori:
behavior197, historical26, slow_flaky12, obsolete4, **critical fuori 0**.

## Implementato

- `scripts/fang-ci-safety nightly [--batch N]`: lotti da 40 dai fuori-CI
  behavior+historical (223 file, 6 lotti); slow_flaky/obsolete in
  quarantena motivata (triage flakiness; ritiro obsoleti solo gate operator).
- `.github/workflows/ci-nightly.yml`: schedule 02:17 UTC + dispatch,
  matrice lotti 0–5 fail-fast false, timeout lotto 1200 s, failure
  **visibile** (niente verde mascherato), leak-scan. CI push invariata.
- `config/coverage-baseline.json` + `fang-ci-safety coverage`: ratchet
  monotono baseline 19,5 tolleranza 0,25; baseline aggiornata solo commit
  dedicato con misura allargata; nessun target globale arbitrario.
- `fang-ci-safety select [--changed ...]`: mappa AST import src/mcp-servers
  → test, test cambiati inclusi, fallback critico se cambiano
  policy/catalogo/CI/hook/pyproject. Acceleratore locale, non prova.

## Residuo onesto

Nightly non ancora eseguita su GitHub: primo run dirà quali lotti sono
stabili; failure → fix, quarantena motivata con review, o obsoleto gate
operator. Promozione a CI fast solo lotti stabili e veloci.
