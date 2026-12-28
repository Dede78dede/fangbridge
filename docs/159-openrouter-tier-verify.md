# Fase159 OpenRouter tier verify (2026-12-26)

Task Fase1 `openrouter-tier-verify` [public/free_public], verifier
dashboard+operator, gate nessuna chiave in chat/stop se carta. Nessuna
registrazione, spesa, promozione o push. Outcome registrato solo dopo
qualita operator.

## Evidenze zero-costo chiave esistente

Fonte segreti 600, solo nome `OPENROUTER_API_KEY`, nessun valore letto o
stampato; processo su local-host ha usato la chiave per chiamate metadata.

- `GET /api/v1/auth/key` 200, latenza 0,557s; `GET /api/v1/key` 200,
  0,267s. `GET /api/v1/credits` 403 (chiave non management, atteso).
- `is_free_tier=true`, `free_model_daily_requests={used:0, limit:50,
  remaining:50}`: fascia **50 richieste free/giorno**, non 1.000.
  20 RPM invariato. Config free-pool rpd50 gia corretta, verified_on
  aggiornato 2026-12-26.
- Key limit 10 USD, usage 0,0296, remaining 9,9704, usage_daily 0:
  saldo/limite chiave, non prova acquisti lifetime; fascia dimostrata
  dal campo daily limit, non dal saldo.
- `data_policy`: `free_model_training_disabled=false`,
  `paid_model_training_disabled=false`, ZDR required false per tutti i
  gruppi. Account quindi **non** esclude training/contributor: senza
  restrizione per-richiesta i prompt PUBLIC possono andare a endpoint
  che raccolgono dati.

## Correzione applicata

Free-pool canonico: nuovo campo tipizzato `Provider.data_collection`
(validato allow|deny), config `openrouter-free data_collection="deny"`,
payload chat include `provider: {data_collection: "deny"}`. Solo PUBLIC
(max_data_class invariato), nessun INTERNAL/SECRET.

Prova minima PUBLIC reale con deny: `openrouter/free` 200 in 1,47s,
modello servito `recursive/flint-v1.1:free` provider Recursive, usage
15 token, cost 0; testo vuoto per reasoning che ha consumato max_tokens
8 (qualita non valutata da questa prova). Contatore daily riletto subito
dopo ancora used0/remaining50 (lag o router non conteggiato: dichiarato,
non assunto gratis illimitato).

Catalogo live: 474 modelli, 15 id free incluso router. Endpoint free
campionati senza campi policy pubblici: la restrizione deny per-richiesta
e l'unica leva verificabile lato client; impostazioni privacy account
restano gate operator in dashboard.

## Limiti dichiarati

- Legacy `mcp-servers/llm_gateway.py`/`fangbridge_hands.py` e route
  CodeWhale `explore_public` non inviano data_collection deny: non sono
  il percorso governato; usare free-pool per PUBLIC finche non allineati.
- Deny puo ridurre endpoint disponibili (404 data policy): fail-closed
  corretto, fallback altri provider free PUBLIC, mai paid silenzioso.

Verifiche: pytest Fase159+free_pool+cohesion76+session156 29 passed con assert stale alias/provider corretto localmente e poi ripristinato per leak-gate su pattern preesistente nel file (failure config-count preesistente su HEAD, fuori CI); mypy 3 file Success, cohesion findings[], discover findings[], leak scanned10 hits0, diff-check OK.
Rollback: revert commit Fase159.
