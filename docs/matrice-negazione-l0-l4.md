# Matrice di negazione L0–L4 — FangBridge/CodeWhale

Data: 21 dicembre 2026 (Fase 3). Principio: ogni livello ha un responsabile,
uno scope dichiarato, un fail mode scelto consapevolmente e un audit.

| Livello | Meccanismo | Scope | Decisione | Fail mode | Audit |
|---|---|---|---|---|---|
| L0 Avviso | `_check_destructive` FangBridge (testuale) | Output tool/agenti | Warn, non blocca | Fail-open | Log applicativo |
| L1 Hook locale | `hooks/tool_call_before_gate.py` regex DENY/ASK, **solo tool shell** (`exec_shell`, `task_shell_start`, `bash`) | Sessione locale | Deny catastrofico / Ask rischioso | **Fail-open** dichiarato: anti-incidente, non confine di sicurezza | `logs/negation-audit.jsonl` (deny/ask) |
| L2 Guardian nativo | Approvazioni CodeWhale: `approval_policy=on-request`, `sandbox_mode=workspace-write` (config progetto); `permission_posture=accept-edits` (settings utente) | Sessione locale, tutti i tool | Ask/Approve/Deny | Fail-closed su ask senza utente | audit CodeWhale |
| L3 Policy remota | `policy.toml` default-deny allowlist, PolicyEngine fail-closed; `shell_exec` remoto chiuso Sprint 0 | Solo canale remoto | Allow nominato / Deny resto | **Fail-closed** | `logs/negation-audit.jsonl` (allow/deny) |
| L4 Isolamento | Profili MCP opt-in (Fase 2: core 5, privilegiato/telefono separati), sotto-agenti toolset ridotto | Subagent/deleghe | Tool non presenti = deny strutturale | Fail-closed | Runtime store sessione |

## Audit unico

File: `~/.deepseek/logs/negation-audit.jsonl`, rotazione semplice a 5 MB
(`.jsonl.1`). Campi: `ts, livello, canale, tool, decisione, regola, sessione`.
Helper L1: `hooks/audit_log.py` (fail-open, mai solleva). L3: `_audit()` in
`mcp-servers/fangbridge_policy.py` (fail-open sull'audit, fail-closed sulla
decisione). Verificato 2026-12-21: deny/ask L1 e deny/allow L3 registrati.

## Limiti dichiarati

- L1 copre **solo shell**: tool MCP con side-effect (credentials, autonomy,
  dbus) sono coperti da L2/L4 (profili), non da regex. L'hook è aggirabile
  (altri tool, encoding): è un guardrail anti-incidente, non un confine.
- L3 vale solo per il canale remoto che passa dal PolicyEngine; non è un
  firewall di rete.
- L0 non blocca nulla: è segnalazione.

## Full-access vs on-request — stato e scelta pendente

Stato attuale verificato: progetto `approval_policy=on-request` +
`sandbox_mode=workspace-write`; settings utente `permission_posture=
accept-edits` (non più full-access come a inizio diagnostica).
Raccomandazione: mantenere on-request + workspace-write come semantica
locale di riferimento; full-access solo come profilo esplicito temporaneo.
**Decisione finale di operator, non applicata in Fase 3.**

## Modelli subagent

Allineati al provider reale DeepSeek diretto: `explorer/general/worker =
deepseek-v4-flash`, `review = deepseek-v4-pro`, seam `deepseek-v4-flash`;
soglie contesto in `~/.deepseek/config.toml` [context] 192k/384k/576k/768k.
OpenRouter resta solo fallback configurato (`deepseek/deepseek-chat`).

## Aggiornamento Fase 15
L1 gate esteso a tool MCP distruttivi per nome (deny wipe/format/drop-database, ask delete/shell/send-sms), lettura allow, fail-open dichiarato, audit JSONL. Dettagli docs/27-fase15-hook-mirati.md.
