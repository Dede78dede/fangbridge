# Fase239 Munito eval live shadow PUBLIC (2026-12-28)

Chiave operator installata come `MUNITO_API_KEY` in
`~/.config/fangbridge/secrets.env` permessi 600, backup preventivo
600 in `~/.config/fangbridge/backups/`, upload rimosso, valore mai
in chat/Git/log. Provider resta shadow PUBLIC, nessun default/live,
mai INTERNAL/SECRET/PII. Promozione solo outcome per cella gate
beneficio >=10% nessuna regressione + gate operator.

Endpoint EU `https://api.eu.munito.ai/inference/v1`, modello
`deepseek-ai/deepseek-v4.1-flash-1017`, quota dichiarata 1M
token/giorno reset 00:00 UTC, contesto free 256k, spare capacity
429/503 con breaker/pacing config (2 RPM).

Eval live PUBLIC 2026-12-28 da local-host:
- models: HTTP200, 11 modelli, modello configurato presente, 173ms.
- adapter eval: 3/4 (JSON, ragionamento, italiano OK; riga tool senza
  schema tool nel request KO), usage totale 421 token, latenza
  445-2119ms.
- tool-schema vero: HTTP200, 1 tool_call, usage 332 token, 649ms.
- streaming: HTTP200, 11 chunk, [DONE], 970ms.
Totale misurato eval+probe: 753 token free, costo 0.

Verdetto: Munito shadow PUBLIC utilizzabile, candidato primario
privacy EU ZDR/no-training dichiarati; giovane/spare capacity,
passport TTL corto e breaker restano. Prossima chiave giro: Regolo
(trial 30gg, timer parte solo con chiave+conferma operator).
