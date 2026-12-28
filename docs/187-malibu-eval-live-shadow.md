# Fase187 Malibu eval live shadow PUBLIC (2026-12-27)

## Stato e privacy

- Chiave `MALIBU_API_KEY` installata da operator via upload, solo
  `~/.config/fangbridge/secrets.env` 600 con backup preventivo 600; valore mai
  mostrato/loggato/committato, upload rimosso.
- Free pool community Apple Silicon **non-TEE**: prompt processati in RAM host
  operatore. Regola permanente: **PUBLIC only, mai INTERNAL/SECRET/PII**.
- Stato `malibu-provider`: blocked -> shadow. Nessuna promozione live/default,
  nessun paid fallback/top-up, default DeepSeek Pro invariato.

## Quota verificata API

`GET /v1/usage`: daily limit 1.000.000 token, remaining 999.323 al controllo,
reserved 677, concurrency limit 2, request rate 30/s, reset 2026-12-27T00:00:00Z.
`GET /v1/balance`: disponibile/speso 0. Fonti ufficiali Malibu confermano 1M
token/giorno modelli standard eleggibili incl. `glm-5.3-flash-uncensored`,
reset 00:00 UTC, community pool non-TEE:
https://malibu.tech/docs/network/metering-and-billing
https://malibu.tech/docs/guides/freebuff-freemilk

## Eval reale PUBLIC

- Adapter eval 4 prompt: 0/4, tutti HTTP 429 dopo 10,6-20,9 s. Usage API
  `failure_reason=all_providers_busy`: capacita community satura, non quota
  esaurita e non chiave invalida.
- `GET /v1/models`: 200, 67 modelli, `glm-5.3-flash-uncensored` presente, 2,7 s.
- Tool calling schema `echo`, `tool_choice=required`: OK call corretta,
  usage prompt 231 completion 32 total 263, latenza 28,9 s.
- Streaming retry singolo: OK, 115 chunk SSE, content OK, usage prompt 178
  completion 113 total 291, latenza 23,2 s.
- Consumo usage riportato tool+stream: 554 total token; eval 429 senza usage.

Verdetto: utilizzabile solo shadow PUBLIC occasionale con timeout/backoff e
circuit breaker latenza/429. Non affidabile come fallback critico finche
all_providers_busy e latenze >20 s restano frequenti.

## Gate

Promozione solo outcome reali, qualita/latenza/429 confrontati, zero critici,
gate operator. Mai top-up/auto-billing senza decisione operator.
