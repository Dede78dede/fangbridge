# Fase238 provider nuovi integrazione shadow PUBLIC (2026-12-28)

operator: tutti i provider possibili nel PC. Integrati come shadow PUBLIC
pubblicabile (mai INTERNAL/SECRET/PII, mai default/live, promozione solo
cella gate10%+gate operator) i GO/condizionati doc237. Registrazioni solo
operator una alla volta, no carta, stop se carta/real-name/documenti.

| Provider | Modello | Limiti | Stato | Registrazione |
|---|---|---|---|---|
| BlockRun | nvidia/nemotron-3.5-lightning | 10/min, 100/ora/IP anonimo | anonimo testabile, failover registra modello effettivo, mai x402 | nessuna |
| FreeInference Harvard | glm-5.3-flash 1M | quota giorno non pubblicata | chiave assente, prompt ricerca pubblicabili | https://freeinference.org |
| Zhipu BigModel | glm-4.7-flash 200k | Flash free, concorrenza ~1 | chiave assente, signup +39 STOP real-name/carta, dati Cina | https://open.bigmodel.cn/ |
| Merkium | charon-1.2 | 30 RPM spacing2s | chiave assente, no-training dichiarato operatore PT | https://chat.merkium.nl |
| KRAFTON Raon | raon-1-mini 262k | free a tempo limiti console | chiave assente, opt-out training PRIMA primo prompt | https://raon-console.krafton.ai/ |
| OpenTyphoon | typhoon-v2.5-30b-a3b-instruct | 5/s 200 RPM | chiave assente, usage per miglioramento | https://playground.opentyphoon.ai/api-key |
| Plugsky | plugsky-lite | 100 req+50k token/giorno 30RPM | chiave assente, failover puo loggare | https://plugsky.com/docs/quickstart |
| Mixlayer | qwen/qwen3.5-4b-free | RPM non pubblicati | chiave assente, stop se carta, ZDR dichiarato | https://console.mixlayer.com/app/api-keys |
| Agnes AI | agnes-3.0-flash | $0 promo fino 2026-12-31 | chiave assente, opt-out, bill $0, mai Pro paid | https://platform.agnes-ai.com/ |
| NovAI | glm-4.7-flash | 10/giorno 5RPM | chiave assente, upstream Cina | https://aiapi-pro.com/register |

Giro key una alla volta in quest'ordine dopo Munito/Regolo: FreeInference,
Zhipu, Merkium, Raon (opt-out), OpenTyphoon, Plugsky, Mixlayer, Agnes
(scade 2026-12-31: priorita se operator vuole provarla), NovAI. Chiave come
file -> secrets.env600 backup600 upload rimosso, valore mai chat/Git,
poi eval PUBLIC `scripts/fang-provider-shadow eval --live --provider X`.

Observe senza wiring/registrazione: LLM.kiwi, SEA-LION, BeatAPI,
NLP Cloud, SiliconFlow internazionale. Scartati registro: Kado, Logfare,
Tubinga/Dartmouth/UNC affiliazione, iFlytek, SiliconFlow Cina, ModelScope.
Catalogo111 componenti92 passport29.

Eval BlockRun anonimo 2026-12-28 da local-host: models 200, chat eval 0/4 HTTP429 Too Many Requests (limite IP/condiviso o capacita free), latenza 0,6-1,4s, costo0. Breaker/pacing, riprovare finestra diversa; non promosso.
