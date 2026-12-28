# Fase 15 — Hook mirati (gate MCP distruttivi)

Data: 2026-12-21. Stato git iniziale: working tree pulito, avanti 1 su origin (push Fase 14 non ancora allineato al momento del controllo; nessuna modifica finché incerto, poi lavoro locale senza push).

## Modifica
`hooks/tool_call_before_gate.py` esteso oltre shell:
- **DENY nome MCP**: wipe, format disk/drive/device, mkfs, drop database/table, delete_all, purge_all, factory_reset.
- **ASK nome MCP**: delete, remove, drop, truncate, destroy, kill, shell, exec, run_command, send_sms/message/email, transfer, payment, purchase, shutdown, reboot.
- **Allow lettura**: search/read/list/get/status/health/show/recall/fetch/query senza pattern distruttivo; core lettura non bloccato.
- Argomenti command/cmd MCP valutati anche con pattern shell esistenti.
- Audit JSONL L1 con regola `mcp:<pattern>`, sessione.
- Fail-open dichiarato: errore hook = allow; lato CodeWhale `continue_on_error` resta la rete. Guardrail anti-incidente, non confine di sicurezza: nomi tool non standard possono sfuggire, argomenti non-command non ispezionati in profondità.

Backup pre-modifica: `~/backups-fangbridge/tool_call_before_gate.py.bak-fase15`.

## Verifica
Payload simulati 11/11: shell deny/ask/allow, MCP wipe/drop-database deny, delete/send_sms/shell_exec ask, engram_search/llm_gateway_status/list_files allow.
Audit: 7 righe L1 sessione fase15 corrette.
Benchmark subprocess payload lettura, n=50: mediana 106,8 ms, p95 138,4 ms, max 169,4 ms (startup Python sotto carico; da monitorare se latenza TUI percepita).
Bug trovato in verifica (`session = session`, mascherato dal fail-open): corretto e riverificato 11/11.

## Matrice aggiornata
L1 ora copre shell + nomi MCP distruttivi. Limiti invariati: fail-open, pattern per nome, L2 guardian CodeWhale e L3 policy remota restano livelli distinti, L4 isolamento profili.

Commit locale, nessun push.
