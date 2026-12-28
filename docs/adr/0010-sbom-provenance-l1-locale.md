# 0010 — SBOM + provenance L1 locale, niente sigstore pubblico

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 §2.5/§2.13, Fase 40

## Contesto

Repo privato personale, nessuna distribuzione esterna. Stato
trovato in Fase 40: `sbom.json` tracciato ma vuoto (0 byte),
`reports/sbom.json` fermo a maggio 2026, `scripts/generate_sbom.sh`
che installava pacchetti con pip a runtime, `cyclonedx-py` rotto
su local-host (shim senza modulo), `docs/sbom.md` che dichiarava SLSA
Level 2 e attestazioni mai esistite. sigstore keyless scrive in
un log di trasparenza pubblico (Rekor): pubblicherebbe metadati
di un progetto che operator vuole privato.

## Decisione

SBOM CycloneDX rigenerato in modo deterministico da
`requirements.lock` (pin + hash) con generatore stdlib
`scripts/generate_sbom.py`, senza installazioni ne' rete; output
canonico `sbom.json` in root. Provenance **L1 locale** in
`docs/provenance-l1.json`: commit sorgente, builder locale,
timestamp, hash SHA-256 di SBOM e materiali (requirements.lock,
pyproject.toml). **Niente** firma sigstore/Rekor pubblico, niente
SLSA 2/3, niente soak, finche' non esiste distribuzione esterna.
Le dichiarazioni SLSA L2 in docs/sbom.md sono corrette in Fase 40.

## Conseguenze

Inventario e provenienza interna verificabili offline; nessun
metadato pubblicato. La provenance L1 non e' attestazione di
terze parti: vale come registro interno, dichiarato come tale.

## Conferma / riapertura

Test Fase 40: SBOM valido, componenti = requirements.lock,
rigenerazione deterministica identica, hash provenance coerenti.
CI esegue `generate_sbom.py --check`. Riapertura: distribuzione
esterna reale -> nuovo ADR su firma/attestazione.
