# 88 — Fase65 proxy locale shadow

Data: 2026-12-24. Stato: shadow completato, nessuna attivazione live/default
CodeWhale, nessun daemon residente, DeepSeek paid escluso, pinning esclusa.

## Implementazione
- `src/fangbridge/proxy_shadow.py`: stdlib ThreadingHTTPServer loopback,
  `/health`, `/v1/models`, `/v1/chat/completions`.
- Modello client `fang/<alias>` da `config/free-pool.toml`; provider solo
  free con `max_data_class=public`.
- Header obbligatorio `X-Fang-Data-Class: public`; INTERNAL/SECRET/mancante
  -> 403 prima del trasporto.
- Streaming SSE e tool_calls passthrough; usage registrato se presente.
- Fallback alias solo su 429/5xx/transport prima di byte al client.
- Timeout upstream dopo invio -> 504 `outcome_unknown`, nessun retry/fallback.
- `Idempotency-Key`: replay in-memory risposte non-stream, hash nel ledger.
- Cancellazione client: generator registra `client_cancelled`.
- Ledger SQLite fuori repo `~/.local/state/fangbridge/proxy-shadow-ledger.sqlite3`
  600, metadati senza prompt/contenuti/segreti.
- Segreti solo nomi env provider selezionato; CLI carica fonte segreti in
  processo senza stamparli.
- CLI on-demand `scripts/fang-proxy-shadow [--port 8765|--smoke]`; stop Ctrl-C.
  Rollback: fermare processo; nessuna config CodeWhale modificata.

## Evidenza 2026-12-24
Test offline unittest: 6 passed (guard, tool/usage, streaming, fallback 429,
outcome_unknown no-retry, idempotency replay). py_compile ok.
Smoke public sequenziale alias emergency-public, prompt sintetico:
- direct openrouter-free: 200, 1.209 s
- proxy: 200, 2.198 s
- proxy stream: 200, 0.949 s, SSE [DONE] presente
- proxy tool: 200, 2.409 s, tool_calls presente
- guard SECRET: 403
- RSS processo smoke: 32.7 MB
Latenza proxy vs direct non appaiata statisticamente (provider/modello free
puo variare, campione 1): overhead locale atteso ms, varianza rete/provider
domina. Qualita non valutata oltre OK/tool-call smoke.

## Exit criteria
PASS: loopback on-demand, PUBLIC guard, streaming/tool/usage, error mapping,
outcome_unknown senza retry, idempotency, ledger/outcome, RSS basso,
rollback immediato, default invariato.
NON provato: sessione CodeWhale multi-turno lunga, cancellazione live,
concorrenza, provider tutti, latenza appaiata p50/p95, INTERNAL (escluso
per design shadow), saldo DeepSeek/paid.

## Raccomandazione
NO live/default ora. Tenere shadow on-demand per sessioni test PUBLIC e
misura appaiata; promuovere solo con gate operator dopo A/B CodeWhale reale,
zero critici dati, overhead p95 accettabile e rollback provato. MCP Free
Router resta percorso principale free.
