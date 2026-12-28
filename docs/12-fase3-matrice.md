# Fase 3 — Matrice di negazione L0–L4

Data: 21 dicembre 2026. operator approvato.

## Implementato

- **Audit JSONL unico** `~/.deepseek/logs/negation-audit.jsonl` (rotazione 5 MB),
  campi `ts, livello, canale, tool, decisione, regola, sessione`.
  Helper `hooks/audit_log.py` fail-open; integrazione L1 in
  `tool_call_before_gate.py` (deny/ask, fail-open invariato) e L3 in
  `mcp-servers/fangbridge_policy.py` PolicyEngine (allow/deny/default-deny,
  decisione fail-closed invariata).
- **Documento matrice** `~/.deepseek/docs/matrice-negazione-l0-l4.md`:
  livelli, scope, fail mode, audit, limiti dichiarati (hook solo shell,
  guardrail anti-incidente non confine), full-access vs on-request.
  Stato attuale: `approval_policy=on-request`, `sandbox_mode=workspace-write`,
  `permission_posture=accept-edits`. Raccomandazione mantenere on-request;
  **scelta finale operator, posture non cambiata**.
- **Modelli subagent già allineati** DeepSeek diretto (flash/pro), soglie
  contesto 192k/384k/576k/768k; OpenRouter solo fallback. Nessuna modifica
  config necessaria.

## Verifiche

- Gate: `mkfs` → deny, `git push --force` → ask, `ls` → allow vuoto rc0.
- Policy: `shell_exec` → default deny, `engram_search` → allow.
- 4 righe JSONL corrette L1 deny/ask + L3 deny/allow; py_compile ok.
- Smoke CodeWhale DeepSeek: OK.

## Git

Commit locale `9bb1178 feat(policy): audit JSONL unico L1/L3 e matrice
negazione L0-L4` (4 file, scan segreti pulito). Nessun push: avanti 1 su
origin, serve approvazione operator. Backup pre-modifica in
`~/backups-fangbridge/fase3-*/`.
