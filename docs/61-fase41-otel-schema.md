# Fase 41 — OpenTelemetry GenAI schema export JSONL (2026-12-22)

Roadmap report 51 approvata da operator; fasi fino a 40 in commit
`1cdd058`; push solo a fine Fase 45. Analisi preliminare, poi
implementazione reversibile, verifica e commit locale con scan
segreti. Nessun push.

## 1. Analisi preliminare (evidenza)

- Git pulito a `1cdd058` (Fase 40), branch master; nessuna sessione
  CodeWhale interattiva attiva (solo 2 MCP analyst leggeri); RAM
  3,4 GiB totali, ~1,25 GiB disponibili: lavoro in sequenza singola.
- Sorgenti metriche JSONL reali in `logs/` (conteggi e sole chiavi
  ispezionati, nessun valore sensibile letto): gateway-router-metrics
  49 righe, turn_usage 133, routing_decisions 42, mcp_calls 635,
  proactive-proposals 50, negation-audit 70. Formati ts misti
  (offset esplicito, `+0100`, naive locale).
- Rischi di contenuto nelle sorgenti: `routing_decisions.features`
  (derivato dal prompt), `mcp_calls.error` (testo libero),
  `negation-audit.sessione` (id), `turn_usage.usage` (dict annidato).
  Decisione: mapping **allowlist-only**, campi non elencati scartati
  (non redatti-e-inclusi); riuso scrub/slug di `fang_log` (Fase 37).
- Nessuna dipendenza OpenTelemetry presente ne' necessaria: SDK +
  collector sarebbero piattaforma pesante su questa RAM per un
  export locale. Schema JSONL documentato, stdlib-only.

## 2. Implementazione

- `src/fangbridge/utils/otel_genai.py`: schema stabile
  `fangbridge.otel-genai/1`, record span OTel-like (resource
  `service.name=fangbridge`, scope, trace/span id deterministici da
  hash sorgente+ts+nome+ordinale, start/end unix nano, status
  ok/error/unset, `events: []` sempre: mai eventi di contenuto).
  Attributi GenAI standard dove esiste equivalente
  (`gen_ai.operation.name` chat/execute_tool/invoke_agent,
  `gen_ai.provider.name`, `gen_ai.request.model`,
  `gen_ai.usage.input_tokens`/`output_tokens`, `gen_ai.tool.name`,
  `gen_ai.agent.name`, `gen_ai.conversation.id` = hash SHA-256
  troncato della sessione, `error.type` tipizzato); il resto nel
  namespace dichiarato `fangbridge.*` (server, costi, cache_hit,
  prompt.length_chars — solo lunghezza, policy level/channel/
  decision/rule, proactive profile/category/status/outcome/
  confidence/servers, operazioni custom
  `fangbridge.proactive_proposal` e `fangbridge.policy_decision`).
- **Export off di default**: `export()` solleva `PermissionError`
  senza `enabled=True` o env `FANG_OTEL_GENAI_EXPORT=1`; CLI
  `scripts/fang-otel-export` senza `--enable` esce 2 e non scrive
  alcun file. Destinazione sempre scelta dal chiamante, file 0600,
  nessuna rete/demone/collector, sorgenti mai modificate.
- Config reale: flag CLI + env documentati qui e in ADR 0012;
  `config.toml` (config CodeWhale con credenziali) non toccato.
- ADR 0012, registri COESIONE/MATRICE-COERENZA/DECISIONS/
  TEST_REGISTRY/REGISTRO-SCARTI aggiornati, test aggiunto al subset
  CI. Backup pre-modifica `~/backups-fangbridge/fase41-20261222/`.
  Rollback: `git revert` del commit di fase (modulo+CLI+docs nuovi,
  nessuna sorgente esistente modificata).

## 3. Verifica

- `tests/test_fase41_otel_genai.py` 7 test stdlib: mapping
  gateway/turn/routing/proactive/audit/mcp, **canarino** (prompt e
  segreto in campi extra, in `features`, in testo errore, dentro
  identificatori e in `usage` annidato: mai presenti nell'export),
  off-di-default (nessun file), env flag, file 0600, determinismo
  id, limit, CLI off/on/list, assenza dipendenza opentelemetry.
- Smoke su dati reali (export temporaneo in /tmp, poi rimosso):
  **979/979 righe** esportate (49+133+42+635+50+70, zero scartate),
  operazioni execute_tool 684 / chat 166 / invoke_agent 9 /
  proactive_proposal 50 / policy_decision 70, status ok 876 /
  error 53 / unset 50, 0 pattern segreto, 0 eventi di contenuto,
  file 0600. CLI senza `--enable`: exit 2, nessun file.
- Subset CI completo in sequenza singola: vedi TEST_REGISTRY Fase 41.

## 4. Blocchi, residui, note

- Nessun blocco di fase. Residui dichiarati: e' un export di schema,
  non telemetria live — nessun collector/backend; un eventuale OTLP
  futuro consuma questo JSONL senza cambiare le sorgenti (ADR 0012).
  Timestamp naive interpretati come ora locale di sistema.
  `fangbridge.cost` (gateway, valuta non dichiarata) distinto da
  `fangbridge.cost_usd` (turn_usage): non inventata una valuta.
- Nota sicurezza fuori fase (da analisi git, valore non letto ne'
  riportato): l'URL del remote `origin` contiene una credenziale
  embedded in chiaro nella config git locale. Raccomandata rotazione
  e passaggio a credential helper/SSH; nessun push in questa fase.
- Checkpoint Task Observer di fase da registrare lato orchestratore
  (subagenti solo report).
- Commit locale con scan segreti, nessun push (fine Fase 45).
