# Fase 6 — OpenFang: analisi utilità/integrazione/eliminazione (sola lettura)

Data: 2026-12-21. Nessuna modifica applicata. Epistemica: **dimostrato** = misurato live; **proposta** = decisione operator.

## Stato live (dimostrato)
- `openfang-daemon` v0.6.9 enabled/running dal boot 13:33, porta 127.0.0.1:4200, health ok. RAM 77,6M (peak 497,8M, swap 108,7M), CPU cumulata 2m29 in 2h28. Figlio node `mcp-server-github` via npx.
- `openfang-local` (script FangBridge `openfang_local.py`) 127.0.0.1:50051, 6,9M, CPU 4,1s.
- 36 agenti: 34 Running su provider `lmstudio` modello `lmstudio-local`, 1 Crashed, 1 Running gemini. LM Studio non in ascolto (nessun listener 1234): inferenza morta. Log: heartbeat unresponsive 8910s, recovery loop.
- Config incoerente: `config.toml` default lmstudio; `openfang.toml` default deepseek/deepseek-chat + provider gemini/openrouter/cerebras. Il demone usa lmstudio: vince config.toml.
- `~/.openfang` 113M (bin 64M, data 44M, workspaces 5,5M). DB: agents 36, sessions 36, memories 9925, audit_entries 63502, usage_events 0, events 0. `.env` permessi 664 con 7 nomi chiave (valori non letti).
- Integrazioni github/gitlab/gmail enabled da maggio 2026.

## Integrazione reale con FangBridge/CodeWhale (dimostrato)
- Core MCP attuale: nessun openfang. Catalogo: `fangbridge-openfang-bridge` (non attivo).
- Riferimenti repo soprattutto runtime/tasks/build/mutants storici; policy.toml nessun openfang.
- Chiamate API recenti: solo health/agents nostri test. Nessun traffico utile dimostrato.
- openfang-local è codice FangBridge che espone VFS MCP su 50051: unico ponte vivo, non nel core.

## Utilità dimostrata vs potenziale
Dimostrata oggi: zero inferenza, zero usage_events, agenti zombie, costo RAM/swap e superficie (porte locali, credenziali 664, integrazioni gmail/github, npx figlio).
Potenziale: Agent OS con hands/agenti persistenti, memoria 9925 record, multi-provider già configurato in openfang.toml. Ma duplica CodeWhale+core MCP+Engram+meta-router su 3,3GiB.

## Opzioni tipizzate
### A. Eliminazione completa
Stop/disable unit, archivio tar ~/.openfang 600, rimozione riferimenti attivi, credenziali revocate/ruotate. Lavoro ~30min. Rischio basso con archivio. Rollback: ripristino archivio+unit. Beneficio: -78M RAM, -superficie, coerenza.
### B. Guscio spento riattivabile (raccomandata subito)
Disable/stop daemon+local, dati intatti, nota riattivazione. Lavoro 5min, rischio minimo, rollback enable --now. Beneficio immediato risorse, decisione finale rimandata con evidenza d'uso assente.
### C. Integrazione vera limitata
Fix config default DeepSeek, 1-2 agenti utili (es. researcher/ops), disabilita altri 34, criteri: risposta reale, costo token, audit L1/L3, RAM cap, 2 settimane uso. Lavoro 0,5-1 giornata + manutenzione. Rischio duplicazione.
### D. Sostituzione con FangBridge esistenti
Funzioni hands/cron/memoria coperte da timer, Engram, meta-router, profili MCP. Lavoro mappatura ~1h, poi A/B. Beneficio coerenza architetturale.

## Raccomandazione
B ora (spegnere guscio zombie, reversibile), osservare 1-2 settimane se manca qualcosa, poi A con archivio oppure C limitata solo con caso d'uso nominato da operator. Non integrare 36 agenti senza provider: è incoerente con matrice negazione e budget risorse.
