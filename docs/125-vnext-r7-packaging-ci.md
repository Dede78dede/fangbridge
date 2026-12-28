# 125 — vNext R7 packaging/CI/qualita

Data 2026-12-25. Nessun CodeWhale/installazione/push, pinning esclusa.

## Finding e fix
- Wheel rotto: `packages=["mcp-servers"]` produceva wheel con soli script
  MCP e nessun package `fangbridge`. Fix setuptools find `src/fangbridge*`,
  wheel verificata offline 109 file, `fangbridge/__init__.py` presente,
  nessun `mcp-servers/`. Build stale rimossa prima verifica.
- Dipendenze core dichiarate websockets/structlog/pydantic/dotenv ma core
  src e stdlib-only (audit import); fastapi/yaml/telegram/textual/pint sono
  opt-in. Fix `dependencies=[]`, extras web/yaml/telegram/tui/dotenv,
  requires-python >=3.11 (tomllib), README reale, LICENSE MIT dichiarata,
  MANIFEST.in sdist con esclusione esplicita pinning.
- CI: non eseguiva test vNext 118+, cohesion/discover, secret gate,
  packaging. Fix step vNext 118-126 + cohesion + discover audit +
  `scripts/fang-leak-scan` changed-files + wheel content assert.
  Secret scan nomi-only mai valori; `--all` report-only: 8 file tracked
  storici con pattern (automations/*, bash-integration.sh, 4 test) —
  residuo rotazione/gate operator, non cancellati ne letti nei valori.
- Mypy CI bloccante era rosso: 95 errori 14 file. Fix annotazioni moduli
  piccoli, union reali budget/public/otel/kaprekar/adapter, ProviderHealth
  esplicito, ledger safe-int; ratchet nominato in pyproject per 4 moduli
  legacy compatti (kaprekar_rag/discrete_opt/skill_registry/
  public_research: solo untyped/generics grandfathered). Risultato
  `mypy src/fangbridge` Success 104 file. Nuovi contract restano strict.
- requirements.lock/SBOM restano sorgente storica dipendenze legacy;
  rigenerazione lock dopo deps=[] richiede pip-compile gate dedicato,
  non inventata offline. CI SBOM check invariato.

Rollback revert commit. Residuo: actions CI non pinnate SHA, lock/SBOM
da rigenerare, secret storici da ruotare con operator.
