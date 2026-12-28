# Fase 5 — Documentazione e consolidamento (21 dicembre 2026)

## Fatto e verificato su local-host

- **README.md riscritto alla realtà**: cos'è FangBridge, architettura, core MCP 5
  + catalogo/profili, matrice L0–L4, segreti fonte unica, provider DeepSeek
  diretto + fallback OpenRouter, servizi attivi, come testare (venv, fast suite
  84 passed/2 skipped, ruff gate, doctor), tabella stato Fasi 0–5, limiti/debito
  dichiarato (ruff ~420 bare-except / ~127 shell=True in mcp-servers, mypy 59
  errori, residuo git, OpenFang, rotazione chiavi, rete ExampleISP), roadmap V-next con
  criteri di accettazione. Nessun segreto/valore.
- **docs/ARCHITECTURE.md** nuovo: componenti, principi, non-obiettivi/rimossi
  (provider 4201, unit stdio, routing duplicato).
- **docs/DECISIONS.md** nuovo: registro epistemico dimostrato/deciso/pendente
  (OpenFang, posture, skills/data, rotazione chiavi, wrapper HTTP, ExampleISP, sudo).
- **Doctor CodeWhale pulito**: rimosse le 8 chiavi config non lette con backup
  `config.toml.bak-fase5-20261221`; `locale`/`cost_currency` ripristinate in
  settings.toml (valori invariati). `codewhale config doctor`: credentials and
  endpoints clean, zero warning. Smoke exec DeepSeek OK.
- **Residuo git inventariato**: 565 file pendenti — skills 411, data 129,
  docs 7, hf-space 4, snapshots 2, oracle-cloud 2, singoli runtime 10 circa.
  Nessuna decisione aperta committata.
- **Git**: commit locale `14f4943` (3 file docs, scan segreti pulito),
  nessun push, avanti 1 su origin. Push Fase 4 risultava già allineato
  all'inizio di questa fase.
