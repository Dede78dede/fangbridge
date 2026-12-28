# Fase 18 — Subagenti nativi + sperimentali lotto 2 (2026-12-21)

## Subagenti
- Inventario: pattern FangBridge hands (delegate/ensemble/prefetch), metaorch, autonomy,
  subagent_tracker_hook. Duplicano orchestrazione nativa CodeWhale: nessun runtime parallelo.
- Config CodeWhale: subagents attivi, max_concurrent 4, explorer/general/worker
  deepseek-v4-flash, review deepseek-v4-pro, approval on-request, posture accept-edits,
  hook tracker spawn/complete registrati. Doctor pulito, smoke DeepSeek OK.
- Convertito in skill TUI `skills/fangbridge-subagents/SKILL.md`: delega autocontenuta,
  verifica separata dal certificatore, segreti least-privilege (fang-secrets run / fang-mcp-run,
  mai valori nel contesto), gate L1, lotti sperimentali, push solo privato su approvazione.

## Sperimentali lotto 2 — test contratto
Initialize + tools/list, timeout 15 s, env senza segreti, nessun tool chiamato. **20/20 pass.**
doc-converter 2, error-boundary 3, debate 1, a2a 5, systemops 2, claw-ssh 4,
engram-sync 2, hands-proactive 1, optimizer 7, prompt-opt 2, context-offloader 3,
semantic-router 2, writer 5, skill-connector 3, metacontroller 1, epistemic 3,
balance-manager 2, fireforget 4, dynamic-model 3, edge-mode 3 (tool).

Nota conteggio: catalogo sperimentale totale 99 (lotto1 ne aveva stimati 97 dopo potatura;
verificato sul catalogo: 99). Testati finora 40, restano 59.

## Valutazione integrazione
- Candidati profilo coding/ops leggeri: error-boundary, systemops, doc-converter, epistemic.
- Utili ma sovrapposti a nativo/router esistente: debate, a2a, hands-proactive, metacontroller,
  semantic-router, dynamic-model, balance-manager, edge-mode, fireforget — non promuovere senza caso d'uso.
- Rischio alto/privilegiato: claw-ssh (SSH), engram-sync (scrittura memoria), writer (scrittura file),
  optimizer/prompt-opt/context-offloader/skill-connector opt-in sperimentale.
- Catalogo aggiornato `_contract_test` per i 20, backup ~/backups-fangbridge/fase18-20261221/.
