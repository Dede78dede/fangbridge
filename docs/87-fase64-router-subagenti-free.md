# 87 — Fase64 router qualita/costo/latenza e subagenti free

Data: 2026-12-24. operator: dopo shadow procedi, Fase64 micro-step.
Nessun DeepSeek paid, push o default cambiato. Scoring deterministico
shadow/opt-in, profili subagenti PUBLIC.

## Implementato
- src/fangbridge/free_pool/router.py: ProviderHealth, score qualita 40
  latenza 25 quota/costo free 20 contesto 15; paid/contesto/tool assenti
  esclusi; prior neutro health ignota; rank con ragioni auditabili.
- Ledger.provider_health: calls/success/quality/errors/token/latenza
  p50/p95 da ledger reale, soli metadati.
- FreePool scored_order=False default: ordine config invariato;
  True solo shadow/esplicito riordina eleggibili dopo quota/breaker/classe.
- Profili explorer/worker/review/vision/emergency-public: alias,
  PUBLIC, contesto 8-32k, schema budget 1500-3500, verifier, escalation
  free -> stop/gate operator, mai paid silenzioso.
- scripts/fang-fase64-router-eval: sola lettura config+ledger, confronto
  config vs scored, nessuna chiamata provider.

## Eval shadow ledger reale
Health presente solo cloudflare/groq/ovh-anon, campioni 1-2 chiamate:
score provvisorio, non promozione. code-public-fast scored:
nvidia-lightning 68.5, zai-flash 64.5, cloudflare 55.0, groq 19.0
(groq penalizzato contesto 7k, p95 31.3s, success ledger 0/2).
review-public scored nvidia 68.5, cohere 60.5, ovh/openrouter 56.5.
Maintenance scored cloudflare/ovh/groq ma manutenzione daily resta
ordine config finche gate operator: campione troppo piccolo e outcome
storici non rappresentativi.

## Test e gate
Unittest Fase64+shadow+Fase63: 10 passed. test_free_pool richiede pytest
assente ambiente, limite preesistente doc84. Gate live scored_order:
outcome reali per provider, A/B qualita/latenza/costo, zero critici D,
schema netto invariato, approvazione operator. Rollback revert commit;
scored_order default False, nessun config/profilo CodeWhale live toccato.
