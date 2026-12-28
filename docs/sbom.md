# SBOM & provenance (Fase 40, ADR 0010)

## SBOM CycloneDX

Output canonico: `sbom.json` in root del repo, generato in modo
deterministico da `requirements.lock` (pin + hash) con il
generatore stdlib `scripts/generate_sbom.py`: nessuna
installazione, nessuna rete, stesso lock = stesso file.

```bash
python3 scripts/generate_sbom.py          # SBOM + provenance
python3 scripts/generate_sbom.py --check  # verifica aggiornamento (CI)
```

Il vecchio `reports/sbom.json` (maggio 2026, versioni stale) e'
stato rimosso in Fase 40; `cyclonedx-py` non e' piu' usato (su local-host
era uno shim rotto senza modulo).

## Provenance L1 locale

`docs/provenance-l1.json` (forma in-toto/SLSA provenance v1):
commit sorgente, builder locale, timestamp, hash SHA-256 di
`sbom.json` e dei materiali (`requirements.lock`,
`pyproject.toml`). E' un registro interno **non firmato**: SLSA
Build L1, niente attestazione di piattaforma.

## Cosa NON si fa (ADR 0009/0010)

Niente firma sigstore/cosign keyless e niente log di trasparenza
pubblico Rekor: pubblicherebbe metadati di un repo privato
personale. Niente SLSA 2/3 ne' soak finche' non esiste
distribuzione esterna. Le precedenti dichiarazioni "SLSA Level 2"
e `gh attestation verify` in questo file erano aspirazionali e
mai attive: corrette in Fase 40.

Riapertura: distribuzione esterna reale, con nuovo ADR.
