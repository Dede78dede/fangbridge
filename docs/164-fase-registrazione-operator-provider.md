# 164 — Fase dedicata registrazione operator: Inferway, Malibu, AI21, Baseten

Data: 2026-12-26. Questa è l'unica fase di integrazione provider che deve
fare operator personalmente. Muse non crea account, non inserisce dati
personali, non accetta termini e non riceve chiavi in chat.

## Regole non negoziabili

- Nessuna carta di credito/debito, nessun top-up, nessun trial che passa
  automaticamente a pagamento.
- Account Italia/Unione Europea accettato esplicitamente.
- Solo classe dati PUBLIC per provider free/trial finché privacy, retention
  e training non sono verificati.
- Stop immediato se quota, modello free, tool calling o termini reali
  differiscono da quanto documentato.
- Chiavi salvate solo da operator in
  `~/.config/fangbridge/secrets.env` con permessi 600; mai chat, Git,
  screenshot o URL.
- Dopo ogni chiave: eval PUBLIC minimo, latenza/tool/429/usage, outcome;
  promozione solo A/B sufficiente, zero critici e gate operator.

## Ordine consigliato

### 1. Inferway

- Obiettivo: provider free shadow PUBLIC già predisposto in free-pool.
- Verificare in registrazione: nessuna carta, Italia/EU accettata, tier
  Free, quota giornaliera reale, modello free disponibile, privacy e
  training sui prompt, cancellazione account/dati.
- Salvare come `INFERWAY_API_KEY` nella fonte segreti 600.
- Stop se chiede carta, top-up, dati eccessivi o quota diversa.
- Dopo: `scripts/fang-provider-shadow status` ed eval live PUBLIC secondo
  doc129; nessun uso INTERNAL/SECRET.

### 2. Malibu

- Obiettivo: secondo provider free shadow PUBLIC predisposto.
- Verificare: login Google/GitHub senza carta, quota reale, modello free
  eleggibile, reset, privacy free non-TEE, cache/log e training.
- Salvare come `MALIBU_API_KEY` nella fonte segreti 600.
- Vincolo permanente finché non cambia evidenza: mai INTERNAL, SECRET o
  PII, perché la route free non è TEE.
- Stop se chiede carta, pagamento, permessi account eccessivi o modello
  free non disponibile.
- Dopo: eval live PUBLIC secondo doc129 e confronto con Inferway/free-pool.

### 3. AI21

- Obiettivo: trial shadow PUBLIC separato, da attivare a ridosso del test
  per non sprecare la finestra del credito.
- Verificare: credito dichiarato, scadenza, nessuna carta, Italia/EU,
  auto-billing assente, privacy/training trial, streaming e tool calling
  reali (non assumere tools con streaming).
- Salvare come `AI21_API_KEY` nella fonte segreti 600.
- Stop se carta, addebito automatico, credito assente o termini diversi.
- Dopo: adapter shadow solo se eval PUBLIC batte free-pool per qualità,
  latenza o affidabilità; altrimenti resta inventario.

### 4. Baseten

- Obiettivo condizionato: solo Model APIs, mai dedicated deployment.
- Verificare prima di creare chiave: importo crediti reale, scadenza,
  nessuna carta, Italia/EU, hard stop a credito esaurito, privacy/training,
  modelli e tool calling.
- Salvare come `BASETEN_API_KEY` nella fonte segreti 600 solo se le
  condizioni sono chiare.
- Stop se importo ignoto con rischio billing, carta, deployment dedicato o
  autoscaling a pagamento.
- Dopo: eval PUBLIC minimo; nessuna promozione senza beneficio misurato.

## Checklist operator per ciascun provider

1. Aprire il sito ufficiale dal browser personale.
2. Controllare paese/EU, carta, quota, scadenza, auto-billing, privacy,
   training, retention e cancellazione.
3. Se una condizione non è chiara: fermarsi e riportare solo il testo
   pubblico della condizione, senza dati personali o chiavi.
4. Creare la chiave con nome FangBridge e permessi minimi disponibili.
5. Impostare budget zero/free-only se la dashboard lo consente.
6. Salvare la chiave nella fonte segreti 600 sul PC, mai in chat.
7. Comunicare a Muse solo: provider, data, quota vista, carta sì/no,
   EU sì/no, chiave salvata sì/no.
8. Muse esegue status/eval PUBLIC, registra outcome e propone
   shadow/osservare/scartare; operator decide promozione o cancellazione.

## Esito atteso della fase

Quattro decisioni separate e documentate, non quattro integrazioni
automatiche. Un provider entra in shadow solo con chiave presente,
condizioni verificate ed eval PUBLIC; resta fuori da default/emergency
finché outcome e gate operator non lo promuovono.

## Aggiornamento 2026-12-27
Inferway e Malibu completate eval live shadow (doc186/187), AXLE completata (doc188). AI21 scartata da operator e rimossa dalla coda (REGISTRO-SCARTI). Baseten completata eval live shadow Model APIs doc189; saldo crediti/carta assente/Enforce budget da confermare console operator.
