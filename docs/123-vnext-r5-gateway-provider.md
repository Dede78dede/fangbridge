# 123 — vNext R5 gateway/provider/quota

Data 2026-12-25. Nessun CodeWhale/live shadow/registrazione/spesa, nessun
push, pinning esclusa. Canonico free: `config/free-pool.toml` +
`fangbridge.free_pool`; `llm_gateway` legacy opt-in, non secondo default.

## Finding dimostrati e fix
- Catalogo: chiave `cohere` duplicata (seconda vinceva in silenzio),
  github-models disabilitato ma in priority/specializations, provider paid
  kimi/zhipu/minimax/longcat/deepseek in `smart_free_first`, learned/ensemble
  potevano scegliere paid/disabled, chiave vuota non rifiutata (branch morto).
  Fix: duplicato rimosso, `disabled`/`anonymous` espliciti, PRIORITY e
  SPECIALIZATIONS solo free eleggibili, paid solo `force_provider` esplicito
  operator (mai disabled), audit catalogo AST/nomi senza valori chiave
  (`llm_gateway_catalog_audit`, `gateway_contract.catalog_audit`).
- Quota: `_track_usage` incrementava prima del check `>=quota`, smart path
  contava doppio, breaker-fail dopo track senza rollback. Fix
  `QuotaBook` reserve/commit/release: reserve prima dispatch conta contro
  quota, commit success/outcome-unknown, release failure certa, settle una
  volta sola, nessun doppio conteggio.
- Retry: retry su ogni errore, body richiesta sovrascritto dalla risposta
  (secondo tentativo inviava stringa JSON). Fix payload immutabile, retry
  solo 408/425/429/5xx/transport, Retry-After cap 5s, 401/403/400/404 no retry,
  parse-fail su HTTP200 commit senza retry stesso provider.
- Circuit: gateway controllava ma non registrava mai success/failure;
  breaker crashava su nome sconosciuto, HALF_OPEN probe illimitate.
  Fix record outcome, init difensivo, single-probe HALF_OPEN con re-claim
  stale, validazione argomenti.
- OpenAI/SSE: tool `llm_gateway_stream` dichiarato ma senza handler, stream
  byte-a-byte decode fragile, niente quota, errore `str(e)` potenzialmente
  con URL chiave, Gemini key in query URL e gemini-pro body/endpoint errati.
  Fix handler stream, decoder incrementale, cap output, errori sanitizzati,
  quota/breaker anche stream, Gemini header `x-goog-api-key` + generateContent,
  stream non-OpenAI rifiutato esplicito, contract OpenAI response/error/SSE
  in `gateway_contract`.
- Quota planner: `used` negativo/non numerico normalizzato, semantica
  reservation dichiarata.

## Residui/gate
Modelli gateway legacy divergono da free-pool verificato (es. groq/cloudflare):
non aggiornati senza eval live gate operator Fase91; force-only elencati
nell'audit. Provider free nuovi Inferway/Malibu/freelm restano blocked
registrazione operator. Rollback revert commit.
