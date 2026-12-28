# Fase186 Inferway eval live shadow PUBLIC (2026-12-27)

## Stato

- Chiave `INFERWAY_API_KEY` installata da operator tramite file upload, salvata solo in
  `~/.config/fangbridge/secrets.env` permessi 600 con backup preventivo 600; valore mai
  mostrato, loggato o committato. Upload locale rimosso dopo installazione.
- Account operator: free daily 1.500.000 token-equivalents Qwen4 35B-A3B Uncensored,
  piu token pack regalo 20.000.000 con scadenza 2027-01-25 (dato console riportato da operator).
- Stato FangBridge: `inferway-provider` da blocked a shadow PUBLIC. Nessuna promozione
  live/default/emergency, nessun paid fallback, default DeepSeek Pro invariato.

## Eval reale PUBLIC

Adapter esistente `scripts/fang-provider-shadow eval --live --provider inferway`:
3/4 passati (json, reason, italiano), tool prompt fallito perche la richiesta eval non
include schema tools. Usage totale eval: prompt 138, completion 380, total 518 token;
latenze 3,0-11,6 s. Reasoning tokens presenti in usage.

Probe dedicata minima:
- `GET /v1/models`: HTTP 200, 28 modelli, `qwen/qwen4-35b-a3b-uncensored` presente, 487 ms.
- Streaming chat: OK, 14 chunk SSE, finish stop, usage prompt 27 completion 21 total 48,
  reasoning 18, latenza 6,1 s.
- Tool calling con schema `echo` e `tool_choice=required`: tool call corretta
  `echo(text=ciao)`, usage prompt 171 completion 46 total 217, latenza 1,8 s.

Consumo misurato complessivo eval+probe: 783 total tokens riportati API. Token-equivalents
console possono differire dai total tokens API; quota residua va letta in console operator.

## Gate

- PUBLIC only finche privacy/retention/training e termini account non sono riverificati.
- Shadow eval/second-opinion; promozione solo outcome reali, qualita/latenza confrontate,
  zero critici e gate operator.
- Pack 20M scade 2027-01-25: usarlo per eval PUBLIC pianificate, non creare dipendenza live.
- Chiave solo processo da secrets.env 600, mai chat/git/log/URL.
