# 134 — Fase96 qualita, sicurezza, backup, maintenance

Data 2026-12-25.

## DONE dimostrato

- Mypy ambiente coerente risolto: venv isolata Python3.14
  `~/.local/share/fangbridge/quality-venv`, mypy2.5.0/pytest9.2.0.
  Fix typing nuovi moduli Fase91-93; mypy src Success 109 file.
  Ratchet legacy 4 moduli resta esplicito pyproject, non nascosto.
- Lock: requirements.lock core rigenerato Python3.14 (core stdlib-only,
  0 componenti), SBOM CycloneDX deterministico rigenerato/check ok,
  provenance aggiornata. requirements-dev.lock con hash da
  requirements-dev.txt; conflitto httpx0.29 vs telegram22.8 risolto
  pin httpx0.28.1 compatibile.
- CI: actions/checkout e setup-python pinnate SHA commit v4/v5,
  install da requirements-dev.lock, test Fasi91-96 aggiunti subset.
- ResourceWarning test R2 file non chiusi corretti Path write/read.
- Soak reale bounded `scripts/fang-soak-bounded`: E2E offline ripetuto,
  deadline/iterazioni, p50/p95, no rete/LLM/dati reali.
- Restore drill sintetico + merge-copy backup600/integrity Fase93;
  restore reale operator resta gate con backup/rollback.
- Maintenance daily free-only invariata, paid_fallback=false;
  monitor/failover rete spenti, nessuna modifica router/power/sudo.
- Secret storici: leak scan changed/origin, nomi soltanto; rotazione
  non riproposta per decisione operator repo privato senza nuova evidenza.

## BLOCKED / gate

CI remota non eseguita finche push operator; soak lungo/restore reale/
maintenance T0+3/+7/+14 richiedono tempo/dati reali e gate. Mypy ratchet
legacy rimozione graduale, non blocco core.

Rollback: revert commit; venv quality rimovibile fuori repo.
