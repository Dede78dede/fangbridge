# Fase233 provider EU/anonimi: Munito, Regolo, Kilo, Pollinations; AI Horde scartata (2026-12-28)

Verdetto operativo: Munito e Regolo pronti per registrazione operator,
Kilo testabile anonimo PUBLIC pubblicabile, Pollinations coda lenta
notturna nella manutenzione daily esistente, AI Horde scartata.
Tutto shadow, nessuna promozione/default, nessun INTERNAL/SECRET/PII
su free/web. Catalogo101 componenti82 passport19.

## Munito — registrazione operator

Link chiavi: https://console.munito.ai/keys
Quickstart: https://docs.munito.ai/quickstart
Rate limits: https://docs.munito.ai/rate-limits

Passi operator:
1. Crea account in console, verifica email e telefono.
2. Nessuna carta: se richiesta, stop e segnala.
3. Se la console offre scelta regione, EU.
4. Create API key con solo permesso Inference; copia una sola volta.
5. Carica la chiave come file, mai in chat/Git; riporta quota/free
   tier visibile e carta richiesta si/no.
Muse poi: installa `MUNITO_API_KEY` in secrets.env600 con backup600,
rimuove upload, eval PUBLIC host EU `api.eu.munito.ai/inference/v1`,
modello `deepseek-ai/deepseek-v4.1-flash-1017`, cap locale/breaker.
Quota ufficiale: 1M token/giorno per DeepSeek V4.1 Flash 1214/1017 e
GLM-5.3-Flash, reset 00:00 UTC, contesto free 256k, spare capacity
429/503. Stato ora: chiave assente, adapter/config/passport pronti.

## Regolo — trial con timer, non ancora iniziato

Dashboard chiavi: https://dashboard.regolo.ai/api-keys
Docs signup: https://docs.regolo.ai/getting-started/sign-up/

Passi operator:
1. Sign Up su dashboard, verifica email.
2. Trial 30 giorni senza carta: se carta richiesta, stop e segnala.
3. Virtual Keys: crea chiave scope minimo se possibile, spending
   limit 0/minimo se disponibile; copia una sola volta.
4. Carica chiave come file, mai chat/Git; riporta inizio/fine trial e
   quota console (1M token/giorno dichiarato, vale console).
Muse poi: installa `REGOLO_API_KEY` secrets.env600 backup600, rimuove
upload e avvia timer locale 30 giorni solo con conferma operator.
Timer fuori repo 700/600, alert a 7/1/0 giorni nella manutenzione
daily, scadenza = stop eval, nessun auto-paid/top-up. Un secondo
start non resetta il timer. Stato ora: chiave assente, timer
not_started, free-pool `free=false` per evitare uso dopo scadenza.

## Kilo — test PUBLIC anonimo

Docs: https://kilo.ai/docs/gateway/models-and-providers
Endpoint: `https://ai-gateway.kilo.ai/api/v1`, anonimo solo modelli
free, limite dichiarato 200 req/ora/IP. Catalogo live da local-host
2026-12-28: models200, 482 modelli, 19 con pricing0/free.
Modello pinnato: `recursive/flint-v1.1:free` (mai `kilo-auto/free`
in eval: selezione casuale/sticky non riproducibile).
Probe PUBLIC sintetico: HTTP200, JSON corretto, usage71 token,
cost0, latenza2736ms. Eval adapter completa PUBLIC: 2/4
(json+ragionamento OK; tool-schema e italiano falliti con output
troncato a256 token), usage totale697 token, cost0, latenza
2,4-9,3s. Shadow utile per task semplici, non affidabile tool/IT. Primo candidato
`prime-intellect/intellect-4:free`: 429 upstream temporaneo.
Caveat: upstream puo loggare prompt/output e usarli per
miglioramento/training; solo PUBLIC pubblicabile, mai dati personali,
INTERNAL o SECRET. Adapter/eval shadow pronti.

## Pollinations — task lenti notturni

Docs: https://github.com/pollinations/pollinations/blob/master/APIDOCS.md
Classic anonimo: 1 richiesta testo ogni 45s/IP, max100/giorno,
prompt <=16000 caratteri, output <=1500 token, modello Nemotron 3.5
Lightning (`openai-fast`), endpoint POST `text.pollinations.ai/openai`.
Implementata coda fuori repo 700/600: enqueue solo
`public_publishable`, guard anti-segreto, manutenzione daily esistente
04:30 processa max3 task con pacing45s, cap locale100/giorno,
402/429 stop senza retry cieco, mai x402/pagato. Coda vuota =
nessuna rete. Nessun nuovo timer/daemon. Risultati stato locale600.
Probe coda PUBLIC 2026-12-28: processed1 queue0 daily1/100,
status200 ok=true latenza2977.86ms.

## AI Horde — scartata

Prompt su macchine di volontari, operatori potenzialmente in grado di
accedervi; coda anonima lenta e modelli/worker variabili. Scartata
anche per test, registrata in REGISTRO-SCARTI. Nessun wiring.

## Gate e rollback

Promozione solo outcome appaiati beneficio mediano >=10%, qualita/
latenza/turni senza regressione, zero critici, gate operator.
Rollback: rimuovere provider da alias shadow/catalogo/passport e
disattivare coda; core-lite/default invariati. Sync pubblico
candidate-230 non include Fase233: gate operator pubblicazione ora o
rebuild candidato includendo Fase233.
