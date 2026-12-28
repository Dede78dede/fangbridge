# 221 — Piano212 Fase2: qualita moduli MCP system, ratchet

Data 2026-12-28. Seconda finestra Fase2: i 27 moduli system
(apt/ssh/dbus/android/chrome/credentials/autonomous/hands/sudo/os)
entrano in gate qualita proporzionato, senza fix di massa cieco.

Misure local-host 2026-12-28: ruff E722=64, S602=67 (131/327 totale
mcp-servers); mypy 244 errori in 16/27 file (no-untyped-call87,
type-arg83, no-untyped-def52, resto22). Baseline in
config/mcp-risk-map.json quality_baseline_system;
`fang-mcp-risk-map check --ruff --quality` in CI: conteggi possono
solo scendere. Fix shell=True/sudo per modulo sistema in finestre
successive con test negativi; nessun modulo diventa live/default.
Scelta importante successiva operator: ordine revisione moduli system
(credentials/autonomous/shell prima raccomandato) vs docs/sync
pubblico Fase5/6. Rollback: rimuovi --quality da CI.
