# Fase 20 — Integrazione proattiva A/B, chrome-devtools eliminato, full mode

Data: 2026-12-21. Nessun push.

## Criterio operator
Dopo test, se funzionano e sono collegati con hook trigger, server e interazioni
sequenziali, devono essere utilizzati e collegati a CodeWhale nelle configurazioni
reali, non solo nei documenti. Scarti/eliminati rimossi dalle config reali e registrati.

## Test tool reali A/B
Candidati 16, tool read-only/sicuri, env senza segreti.
Promossi 12: fangbridge-diag, fangbridge-contract, fangbridge-circuit-breaker,
fangbridge-skill-tracker, fangbridge-error-boundary, fangbridge-systemops,
fangbridge-epistemic, fangbridge-audit, fangbridge-code, fangbridge-semantic-cache,
mem-context, fangbridge-memory.
Non promossi, in REGISTRO-SCARTI: fangbridge-doctor (tool reale timeout 30s),
fangbridge-master-index (index_build_all internal error), fangbridge-playbooks e
fangbridge-engram-knowledge (nessun tool read-only sicuro testato).

## Configurazioni reali
- Core `mcp.json` e `mcp-profiles/core.json`: 7 server, aggiunti diag+contract
  leggeri verificati tramite wrapper segreti.
- Profilo coding: 13 server (9 A promossi). Memoria: 4 (3 B promossi).
  Nuovo profilo proattivo: 12 promossi. Sperimentale: 84.
- Catalogo: promossi status active, profilo coding/memoria, esito tool reale;
  chrome-devtools rimosso.
- Meta-router: nuovo tool `fang_propose` trigger→sequenza read-only→profilo,
  metriche JSONL `logs/proactive-proposals.jsonl`, comando `fang-proactive-metrics`.
- Skill `fangbridge-subagents`: sequenze proattive e full mode.
- Hook L1 invariato e verificato deny delete_all con audit.

## chrome-devtools eliminato
Decisione operator. Rimosso da catalogo e profilo sperimentale; nessun riferimento
in mcp.json/catalogo/profili/config CodeWhale. Nessun file server locale (npx):
archiviata entry catalogo fuori repo con SHA256SUMS. CLASSIFICA-99 e
REGISTRO-SCARTI aggiornati come eliminato. Riferimenti storici nei report restano.

## Full mode agenti/sub
Backup config in backups-fangbridge fase20. Impostati
`permission_posture="full-access"`, `approval_policy="never"`,
`sandbox_mode="danger-full-access"`. Doctor pulito.
Rischio: agenti/sub possono scrivere senza approvazione; restano gate L1
deny/ask distruttivi, audit e segreti least-privilege mai nel contesto.
Rollback: ripristinare backup o permission_posture accept-edits,
approval_policy on-request, sandbox_mode workspace-write.
E2E sequenziale sandbox temporanea: subagente CodeWhale ha creato e verificato
prova.txt FASE20_OK, file test rimosso con la sandbox.

## Verifiche
Doctor clean; contratto coding+memoria 17/17; fang_propose sequenza diagnosi;
metriche proposte 1; L1 deny+audit; E2E full mode subagente OK.
