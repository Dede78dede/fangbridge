# 100 — Fase75 osservabilita' outcome/alert su ledger esistente

Data: 2026-12-24. Sequenza Fasi71-76 autorizzata operator, Muse diretto,
nessun push/live/default, pinning esclusa per sempre, sudo/monitor
invariati: nessun timer/monitor nuovo, nessun invio esterno.

## L0 inventario (reale local-host 2026-12-24)

Ledger esistenti Fase66 (`scripts/fang-observability --json`, sola
lettura metadati): free-pool 5 chiamate (groq 2, ovh-anon 2, cloudflare
1; successi 1; token 78/8; outcome coverage 1.0; alert success_rate
cloudflare 0/1 e ovh-anon 0/2, campioni piccoli), embed shadow 18/18
successi (cache hit 80, testi 264), proxy shadow 3/3. Nessun prompt/
risposta/segreto nei ledger letti. Gap: niente alert auth/429/unknown/
stale, niente schema outcome allowlist riusabile, niente dedup.

## Implementato (estensione, non nuovo sistema)

`src/fangbridge/observability.py` esteso, API Fase66 invariata:
- Summary per sezione/provider: `outcome_unknown_ratio`, `last_ts`,
  `auth_errors` (401/403), `rate_limited` (429) in aggiunta a
  calls/success/token/latenza p50-p95/outcome/coverage/errori.
- Alert nuovi a soglia: auth_errors >=3 (chiave scaduta?), 429 >=5,
  outcome_unknown ratio >0.2 con >=10 chiamate, ledger free-pool stale
  >48h, success_rate embed/proxy shadow <50% con >=5 chiamate. Restano
  quota RPD >=80%, success provider, coverage <50%, breaker aperto.
- `normalize_outcome_record`: schema outcome allowlist-only
  (decision_id/ts/component/provider/model/data_class/outcome/
  error_type/latency/token/cache/breaker), prompt/segreti/testo libero
  scartati, session id solo hash troncato, `unknown` esplicito con
  motivo enumerato (timeout_no_confirm/process_dead/not_recorded/
  provider_no_response), mai retry loop su unknown.
- `dedupe_alerts`: dedup puro per (kind,provider) con cooldown 24h
  default, stato dict del chiamante: pensato per digest daily esistente,
  nessun monitor frequente ne' paging.

Costo: free/trial = 0 dichiarato; paid non registrato, mai stimato.
Valuta non dichiarata perche' nessun costo paid nei ledger.

## Verifica

local-host 2026-12-24: unittest Fase75+Fase66 5 passed (canary assente da
record/report, fixture auth/429/unknown alert corretti, baseline sana
zero alert, dedup/cooldown provati); report reale invariato negli alert
(success_rate cloudflare/ovh-anon), nuovi campi presenti
(unknown_ratio 0.0, auth 0, 429 0, last_ts). Secret scan diff: 0. Rollback: revert commit Fase75; ledger
originali mai modificati (sola lettura mode=ro).

## Residui/gate

Soglie da rivedere con operator sui dati al check-in metriche 2027-01-04
(T0+14 Fase52b): campioni attuali piccoli, alert operativi non
promozione provider. Digest nel run daily e stato ack persistente:
solo se operator li vuole, nessuna attivazione in questa fase.
