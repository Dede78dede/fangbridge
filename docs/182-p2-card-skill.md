# 182 — P2 card v2 + skill precision/conflict (2026-12-26)

**Shadow, nessuna promozione default/live, nessun push implicito.**
Implementa doc181: Atlas resta canonica, meta-router MCP shadow,
core-lite invariato, rollback card v1/core-lite.

## Implementato
- `src/fangbridge/p2_card_skill.py` + `scripts/fang-p2-card-skill
  eval|card|conflicts|stats`.
- Card v2 on-demand in Atlas (`card_v2`, indice residente invariato):
  `examples` argv tipizzato/data-class/scope, `anti_use`,
  `failure_modes`, `fallback`, `p95`, `decay`, `definition_hash`,
  `protocol`, `profile_refs`, rollback. Budget blocco v2 ≤300 token
  approx sulle 12 capability frequenti.
- 12 frequenti: capability-atlas, metarouter-mcp, gateway-patterns,
  wolfram-public, sympy-local, axle-lean, skill-registry,
  cohesion-check, discoverability, lazy-executor, ram-manager,
  observability.
- MCP: rug-pull `blocked_rugpull`, protocollo legacy/stateless da
  verificare, discover/cache/MRTR/Tasks/Skills-over-MCP solo se
  dimostrato, Apps UI TUI non promessa, OAuth plugin non assunto.
- SECRET mai web/free/skill; fallback mai silenzioso paid/free remoto
  per INTERNAL/SECRET (Wolfram→SymPy locale).
- p95/decay da outcome ledger reale read-only: p95 solo n≥10,
  altrimenti `UNKNOWN`; decay propone revisione, mai promuove/declassa.
- Skill conflict: overlap tag Jaccard≥0.5 e ≥3 tag → escalation
  operator/CLI canonica, carica max1 skill, mai doppia residente.
  Skill remota/Skills-over-MCP Beta: digest+approval+scan, no auto-trust.

## Esperimenti P2.0–P2.4
- Dataset `config/p2-selection-dataset.json`: 36 casi dichiarati
  (task reali riformulati + sintetici), expected/anti/data-class/
  skill_expected. Sintetici non sono outcome reali.
- P2.0/P2.1 A/B selezione v1 (id/when/gate/doc) vs v2 (+card_v2/tags):
  metriche precision@1/@3, recall@3, anti false-positive.
  Risultati misurati sotto dopo run CLI.
- P2.2 p95/decay: ledger reale, UNKNOWN se n insufficiente.
- P2.3 skill precision/conflict: precision/recall skill_expected +
  coppie conflitto su registry reale.
- P2.4 promozione: **non eleggibile** — servono ≥25 campioni reali/
  variante, qualità pari, beneficio, zero critici, gate operator.
  A/B selezione è proxy deterministico, non prova token/turni reali.

## Gate e rollback
Gate shadow: precision/recall v2 non inferiori v1, card v2 ≤300 token
frequenti, zero dispatch blocked/SECRET web, cohesion/discover puliti.
Rollback: rimuovi `card_v2`/flag v1, profilo core-lite invariato,
skill registry metadata precedente. Nessun gateway residente,
registrazione, spesa o push.

## Risultati misurati
Da aggiornare con output `scripts/fang-p2-card-skill eval` prima commit.
