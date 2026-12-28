# Fase189 Baseten eval live shadow PUBLIC (2026-12-28)

## Stato

- Chiave `BASETEN_API_KEY` fornita da operator tramite file upload, salvata solo in
  `~/.config/fangbridge/secrets.env` permessi 600 con backup preventivo 600; valore mai
  mostrato o committato. Upload locale rimosso dopo installazione.
- AXLE non serve reinviarla: chiave gia installata ed eval live completata doc188.
- Baseten non e free tier perpetuo: nuovi workspace ricevono crediti iniziali, importo
  non pubblicato. Saldo crediti, assenza carta e budget mensile con Enforce budget
  restano da confermare nella console operator; eval riuscita non li dimostra.
- Stato FangBridge: `baseten-provider` shadow PUBLIC, Model APIs only. Mai dedicated
  deployment o training: Enforce budget ferma solo Model APIs. Nessuna promozione
  live/default/emergency, default DeepSeek Pro invariato.

## Eval reale PUBLIC

Modello scelto per costo/contesto: `deepseek-ai/DeepSeek-V4-Flash-0731`,
endpoint OpenAI-compatible `https://inference.baseten.co/v1`, context 1.048.576,
pricing riportato da `/v1/models`: input 0.13 USD/M, output 0.26 USD/M,
cached input 0.028 USD/M.

- `GET /v1/models`: HTTP 200, 26 modelli, 2.368 ms.
- JSON: OK esatto, usage total 66, 1.063 ms.
- Ragionamento 17*6: OK `102`, usage total 58, 844 ms.
- Italiano: troncato a `Il` con max_tokens 64 per reasoning tokens, usage total 83,
  1.181 ms; adapter eval usa max_tokens 256.
- Tool calling schema `echo`: 1 tool call, usage total 339, 679 ms.
- Streaming: HTTP 200, 10 chunk, usage total 27, 889 ms.
- Adapter `scripts/fang-provider-shadow eval --live --provider baseten`: 3/4
  (json, reason, italiano), tool prompt fallito perche la richiesta eval non include
  schema tools; usage total 531, latenze 720-1.778 ms.
- Usage complessivo misurato probe+adapter: 1.104 total tokens.

## Gate

- PUBLIC only finche saldo crediti, carta assente, Enforce budget e termini account
  non sono confermati da operator in console.
- Shadow eval/second-opinion; promozione solo outcome reali, qualita/latenza/costo
  confrontati, zero critici e gate operator.
- Chiave solo processo da secrets.env 600, mai chat/git/log/URL.
- Fonti: https://docs.baseten.co/inference/model-apis/overview e
  https://docs.baseten.co/organization/billing
