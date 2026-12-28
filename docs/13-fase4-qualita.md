# Fase 4 qualità — FangBridge su local-host (2026-12-21)

## Ambiente test
- Venv dedicato `~/venvs/fangbridge` (Python sistema 3.14.4): pytest 9.2.0, ruff 0.17.8, mypy 2.5.0, hypothesis 6.177.1, PyYAML 6.0.5.
- `requirements-dev.txt` aggiunto al repo con versioni verificate.

## Fast suite (reale)
Subset rappresentativo policy/gateway/mcp/import: **84 passed, 2 skipped, 1 warning in 12,54 s**
(`test_defense_policy`, `test_gateway_mock`, `test_mcp_quick`, `test_import_gateway/memory/router`).
`hooks/test_hooks.py` eseguito come script: exit 0, gate deny/ask corretti.
Suite completa (1.828 funzioni dichiarate) non eseguita in questa fase: resta da schedulare con timeout lungo.

## Ruff (src+hooks+mcp-servers, conteggi per regola)
Top: W293 1601, E701 1058, E501 1001, E702 723, **E722 bare-except 420**, I001 326, E401 270, F401 259.
Critiche: BLE001 blind-except 411, S607 partial-path 247, **S602 shell=True 127**, invalid-syntax 16.
Hooks: 0 bare-except, 0 shell=True; 29 BLE001 quasi tutti fail-open dichiarati (hook non devono bloccare).
Fix applicato: noqa motivato in `hooks/audit_log.py`. Gate CI: `ruff check hooks --select E722,S602` verde.
Debito residuo: 420 bare-except e 127 shell=True soprattutto mcp-servers — da affrontare per modulo critico (sentinel/shell/gateway), non in massa.

## Mypy (src/fangbridge, strict da pyproject)
Prima: 62 errori in 10 file (57 file controllati). Fix banali type-ignore malformati
(`patterns/mixture.py`, `core/bridge.py`): **59 errori in 8 file**. Resto documentato:
annotazioni mancanti, `dict` senza parametri, `llm_gateway_call` inesistente in memory_tiers.
CI: mypy non bloccante finché debito non scende.

## CI
`.github/workflows/ci.yml` riscritta realistica (prima: 10 stage SLSA/SBOM/benchmark non allineati):
checkout, Python 3.13, install requirements-dev, ruff gate hooks, fast suite, mypy non bloccante.
YAML validato. Nessun segreto in CI. Permessi ridotti a contents:read.

## Git
Commit locale `5f69afd chore(quality): venv dev, fast suite CI, ruff gate hooks, fix type-ignore`
(5 file, scan segreti pulito). Nessun push: avanti 1 su origin, approvazione operator richiesta.
File runtime modificati nel working tree non toccati/committati.
