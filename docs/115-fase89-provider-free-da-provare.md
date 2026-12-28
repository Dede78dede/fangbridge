# Fase89 — Provider/agenti free da provare, osservare, scartare

Data registrazione: 2026-12-25. Decisione operator: salvare tutto da
provare domani/dopodomani; nessuna registrazione, spesa, installazione
o attivazione live in questa fase. Uso personale, hardware/token
limitati, classi dati rigide.

## Da provare shadow PUBLIC

| ID | Evidenza/claim verificato | Gate prima integrazione |
|---|---|---|
| `malibu-provider` | 1M token/giorno free no-card dichiarato ufficiale, reset UTC, OpenAI/Anthropic, MCP/tool-calling dichiarati; free solo pool standard | Registrazione operator senza carta; solo PUBLIC; eval quota/modelli/tool/streaming/latenza/qualita; prompt free non TEE, mai INTERNAL/SECRET/PII |
| `inferway-provider` | Free no-card OpenAI-compatibile, streaming/tool dichiarati; pagina ufficiale 1,5M/giorno, claim 2M+600K datato/incoerente | Registrazione operator senza carta; verificare quota reale console; solo PUBLIC; eval tool/latenza/privacy/upstream |
| `freelm-pool` | Libreria locale MIT, pool 9+ provider gia presenti, OpenAI locale/streaming/tool/failover; non crea token | Pin versione+hash, sandbox PUBLIC, chiavi esistenti least-privilege per nome; benchmark contro proxy/router FangBridge, adottare solo se vince token/latenza/qualita/RAM |

Ordine prova suggerito: Inferway, Malibu, freelm. Ogni prova:
task PUBLIC sintetici, cap token/turni, ledger outcome, zero
INTERNAL/SECRET remoto, stop su carta richiesta/429 storm/tool
incompatibile/privacy non chiara. Promozione solo eval + gate operator.

## Osservare

| ID | Motivo | Gate |
|---|---|---|
| `oneai-provider` | Nome/quote instabili, free daily e piano Verified Go circa $5 | Audit identita/termini/upstream; nessuna spesa senza gate operator |
| `janus-agent` | Pattern manifest live/cooldown/failover utile | Osserva; installazione solo pin+hash/sandbox PUBLIC; non sostituisce CodeWhale |
| `prometheus-cli` | Pattern pool/cascade; circa 155K richieste/giorno e somma teorica quote altrui | Osserva; installazione solo pin+hash/sandbox PUBLIC |
| `opencode-console` | Modelli free limitati, free chat richiede OpenCode | Shadow agente separato PUBLIC; non provider gratuito per CodeWhale; privacy per modello |

## Scartati ora

| ID | Motivo | Riattivazione |
|---|---|---|
| `apinex-provider` | Top-up richiesto, operatore giovane, identita/giurisdizione deboli, prezzi/quote anomali | Audit completo + gate spesa operator; mai INTERNAL/SECRET |
| `mforege-agent` | Agente personale duplicato, maturita limitata | Solo pattern UI diff/sessioni dimostrato + gate operator |

## Registrazione/coesione

- `config/tool-catalog.json`: 9 voci, candidati/osservati `blocked`
  finche gate non superati, scarti `excluded`; mai default/core.
- `config/component-state.json`: stessi ID/stati, fonte unica stato.
- `docs/COESIONE.md` e `docs/REGISTRO-SCARTI.md`: decisione e
  riattivazione registrate.
- Segreti: solo nomi env se/quando operator crea chiavi; valori mai in
  repo/chat/log/URL. Registrazioni e spese restano azioni operator.
