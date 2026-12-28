# Provider free token — tabella completa FangBridge/CodeWhale (2026-12-28)

Verifica: repo operante su `local-host` (`~/.deepseek`, HEAD Fase239),
`config/free-pool.toml`, `config/tool-catalog.json` (111 entry), `config/capability-passports.json`
(29 passport), `config/manus-shadow.toml`, `config/math-formal.toml`,
`docs/REGISTRO-SCARTI.md`, nomi (mai valori) in `secrets.env` 600.
Quote = dichiarate in config/console alla data `verified_on`; dove UNKNOWN
è scritto UNKNOWN, non stimato. Tutti i provider free/trial: **solo PUBLIC**
(Kilo/Pollinations solo PUBLIC pubblicabile), mai INTERNAL/SECRET/PII.
Default CodeWhale operator resta DeepSeek V4 Pro (pay, credito esaurito al
2026-12-28); nessun free lo sostituisce per sessioni agentiche lunghe.

## 1. Attivi / live (free-pool manutenzione e second-opinion)

| Provider | Stato | Modello | Limiti free dichiarati | Chiave | Note |
|---|---|---|---|---|---|
| OVH AI Endpoints (anon) | live, manutenzione | gpt-oss-20b | 2 RPM, 200 RPD, 2M TPD, ctx 131k | nessuna (anonimo IP) | EU, no-store/no-training dichiarati; saturazione possibile |
| OVH anon 120B | live, second-opinion | gpt-oss-120b | 2 RPM, 100 RPD, 2M TPD | nessuna | come sopra |
| OVH Guard | live, guard | Qwen3Guard-Gen-8B | 2 RPM, 200 RPD, 2M TPD | nessuna | classificatore sicurezza |
| Groq | live, manutenzione | openai/gpt-oss-20b | 10 RPM, 100 RPD, 8k TPM, 200k TPD, ctx 7k | presente | limiti bassi; ZDR non verificata |
| Groq Guard | live, guard | meta-llama/llama-prompt-guard-2-86m | 10 RPM, 100 RPD, 500k TPD | presente (stessa) | prompt-injection guard |
| Cloudflare Workers AI | live, manutenzione + embed shadow | @cf/meta/llama-3.3-70b-instruct-fp8-fast | 10.000 Neurons/giorno; config 60 RPM/500 RPD/1M TPD | presente | privacy console non verificata |
| OpenRouter free | live, second-opinion/emergency | openrouter/free (router) | 20 RPM, **50 RPD** (non 1.000), 1M TPD config | presente | `data_collection=deny` nel free-pool; no ZDR |
| NVIDIA trial | live, second-opinion | nvidia/nemotron-3.5-lightning-30b-a3b | 40 RPM, 500 RPD config | presente | trial/prototyping, contenuti usabili per miglioramento NVIDIA |
| z.ai Flash | live, second-opinion/vision | glm-4.6v-flash | 5 RPM, 200 RPD config | presente | free intermittente, 429 overload, breaker |
| Cohere trial | live second-opinion + embed shadow | command-r7b-12-2024 (+ embed/rerank) | 20 RPM, 100 RPD config | presente | trial non produzione |
| freelm | opt-in | pool locale su chiavi esistenti | dipende dai provider sotto | n/a | libreria isolata, A/B nessun vantaggio sufficiente |
| Gemini | gateway funzionante (non free-pool) | Gemini (gateway) | quota free account, non in config pool | presente | usato fuori pool; INTERNAL mai free |

Alias live: maintenance = OVH/Groq/Cloudflare (max 1/giorno, solo free,
mai paid fallback); guard = Groq/OVH guard; public-second-opinion =
OVH-120B/OpenRouter/NVIDIA/z.ai/Cohere; code-public-fast, review-public,
vision-public, emergency-public come in `free-pool.toml`.

## 2. Shadow PUBLIC con chiave installata (eval fatta, non default)

| Provider | Stato | Modello | Limiti | Eval/evidenza | Caveat |
|---|---|---|---|---|---|
| Inferway | shadow | qwen/qwen4-35b-a3b-uncensored, ctx 500k config | 1,5M token-eq/giorno + pack regalo 20M **scade 2027-01-25** | adapter 3/4, streaming/tool OK, ~783 token prova | uncensored; usare pack solo task PUBLIC utili |
| Malibu | shadow | glm-5.3-flash-uncensored | 1M/giorno (999.323 residui al check), concurrency 2 | eval 429 `all_providers_busy`, tool/streaming OK 23–29s | community non-TEE, breaker 429/latenza |
| Baseten | shadow, crediti trial | deepseek-ai/DeepSeek-V4-Flash-0731, ctx ~1M | crediti iniziali importo **non pubblicato**; prezzo 0,13/0,26 USD/M in/out | models 26, probe JSON/reason/tool/stream OK, usage 1.104 | solo Model APIs, mai dedicated/training; saldo/carta/Enforce budget da confermare console operator; rotazione chiave consigliata (frammento in log interni) |
| Manus | shadow, task API v2 | profilo lite (non chat OpenAI) | cap locali 100/task, 300/giorno, 1.500/mese; free 1.000 signup + 300/giorno login dichiarati | prova PUBLIC minima OK, `credit_usage=null` | consumo reale non esposto API; task privato, no connettori/file/device |
| Munito AI (FR/EU) | shadow, chiave installata | deepseek-ai/deepseek-v4.1-flash-1017, ctx free 256k | **1M token/giorno** reset 00:00 UTC, spare capacity 429/503, pacing 2 RPM | eval 3/4 usage421, tool-schema/streaming OK, models200/11, totale753 token | EU host `api.eu.munito.ai`, ZDR/no-training dichiarati, giovane TTL corto/breaker; doc239 |
| AXLE (Lean) | shadow, formale | environment lean-4.28.0 | quota UNKNOWN | check/verify/sorry corretti ~0,7–1,0s | solo PUBLIC, share_url vietato |

## 3. Shadow anonimi senza chiave (predisposti Fase233)

| Provider | Stato | Modello | Limiti | Eval | Caveat |
|---|---|---|---|---|---|
| Kilo AI Gateway | shadow anonimo | recursive/flint-v1.1:free (pinnato), ctx 262k | 200 req/ora/IP dichiarati; config pacing 3 RPM | 2/4 (JSON/reason OK, tool/italiano KO), 697 token | upstream può loggare/trainare: solo PUBLIC pubblicabile; mai `kilo-auto/free` in eval |
| BlockRun | shadow anonimo | nvidia/nemotron-3.5-lightning | 10/min, 100/ora/IP, body<=128KB | eval Fase238 | host puo usare prompt miglioramento, failover cambia modello, mai x402 |
| Pollinations | shadow coda notturna | openai-fast / Nemotron 3.5 Lightning | 45s tra richieste, 100/giorno/IP, prompt ≤16k char, output ≤1.500 token | probe OK 1/100, ~3,0s | cache/community fuori controllo; max 3 task/notte manutenzione 04:30; mai x402 |

## 4. Mancano chiave / registrazione operator (predisposti, bloccati)

| Provider | Stato | Modello previsto | Limiti dichiarati | Cosa manca | Note |
|---|---|---|---|---|---|
| Regolo.ai (Italia/Seeweb) | shadow bloccato, trial | Llama-3.3-70B-Instruct | trial 30 giorni, ~1M token/giorno riportato (vale console), fair-usage | account operator, Virtual Key file 600, avvio timer | ZDR RAM-only dichiarata, no training, no carta, nessun addebito automatico; timer 30g alert 7/1/0, `free=false` finché non attivo. Link: https://dashboard.regolo.ai/api-keys |

| FreeInference Harvard | shadow bloccato | glm-5.3-flash 1M | quota giorno non pubblicata reset UTC | account email no carta | prompt ricerca loggabili/pubblicabili, solo pubblicabile. https://freeinference.org |
| Zhipu BigModel | shadow bloccato condizionato | glm-4.7-flash 200k | Flash free concorrenza ~1 | signup +39 STOP real-name/carta | dati Cina. https://open.bigmodel.cn/ |
| Merkium | shadow bloccato | charon-1.2 | 30 RPM spacing2s | account no carta | no-training dichiarato PT. https://chat.merkium.nl |
| KRAFTON Raon | shadow bloccato | raon-1-mini 262k | free a tempo limiti console | social login + opt-out PRIMA prompt | training salvo opt-out. https://raon-console.krafton.ai/ |
| OpenTyphoon | shadow bloccato | typhoon-v2.5-30b-a3b-instruct | 5/s 200RPM | account email no carta da confermare | usage miglioramento. https://playground.opentyphoon.ai/api-key |
| Plugsky | shadow bloccato | plugsky-lite | 100req+50k/giorno 30RPM | account email no carta | failover puo loggare. https://plugsky.com/docs/quickstart |
| Mixlayer | shadow bloccato | qwen/qwen3.5-4b-free | RPM non pubblicati | account stop se carta | ZDR dichiarato, 4B. https://console.mixlayer.com/app/api-keys |
| Agnes AI | shadow bloccato promo | agnes-3.0-flash | $0 fino 2026-12-31 | account+opt-out+bill $0 | mai Pro paid. https://platform.agnes-ai.com/ |
| NovAI | shadow bloccato | glm-4.7-flash | 10/giorno 5RPM | account email no carta | upstream Cina. https://aiapi-pro.com/register |

Giro key concordato: una alla volta, file → `secrets.env` 600 con backup
600, upload rimosso, valore mai in chat/Git; poi eval PUBLIC shadow.

## 5. Opt-in / servizi free non-LLM o locali

| Servizio | Stato | Limiti | Chiave | Note |
|---|---|---|---|---|
| Wolfram MCP | opt-in PUBLIC | quota UNKNOWN | nessuna (endpoint pubblico governato) | evaluator solo `--operator-ok`; 10/10 prove, mediana ~9s |
| SymPy locale | shadow/opt-in locale | timeout 10s, RAM 512MB config | n/a | parser AST proprio, unico ammesso INTERNAL; 7/7, ~1,4s |
| Tavily search | opt-in | quota free account | presente | search, non token LLM |
| Context7 docs | opt-in | quota free account | presente | documentazione librerie |
| arXiv / Exa / Firecrawl keyless | opt-in PUBLIC | rate-limit anonimi | nessuna | ricerca/fetch pubblici |
| Ollama locale tiny | presente, non agente | RAM local-host 3,3GB | n/a | modelli troppo piccoli per CodeWhale |
| DeepSeek V4 Pro/Flash | default pay operator | saldo pay (esaurito 2026-12-28) | presente | Pro default interattivo; peak lun–ven 01–04/06–10 UTC prezzo doppio |

## 6. Scartati / blocked / observe (motivi)

| Provider/servizio | Verdetto | Motivo |
|---|---|---|
| AI21 | scartata (decisione operator) | trial breve/credito a scadenza, privacy trial debole |
| Sarashina | scartata (decisione operator) | solo residenti Giappone, non GDPR/EU AI Act, input/output per training |
| AirLLM commerciale | scartata | router senza token free: modelli pay a carico utente, trial 6 mesi |
| AirLLM open source | scartata | inferenza layer-wise richiede GPU/VRAM; local-host CPU 3,3GB inadatta |
| AI Horde | scartata | prompt su macchine di volontari accessibili agli operatori, coda lenta, modelli dinamici |
| AxForge | NO-GO/observe | 3M/30g e contesti 262k–1M ma card check Stripe obbligatorio (regola no-carta) |
| Volcano Ark (ByteDance) | scartata | real-name cinese (documento, foto, facciale, UnionPay), quota collaborazione pagata con dati per training |
| Meituan LongCat | scartata/observe | eleggibilità EU non dimostrata, saldo 0/402 senza verifica identità, no impegno GDPR/no-training (chiave storica presente in secrets, non usata) |
| ModelScope (Alibaba) | scartata/observe | binding Alibaba Cloud real-name sito Cina; account internazionale non accettato |
| Baidu Qianfan | scartata | real-name domestico prima della API key, nessuna eleggibilità EU |
| Gateway cinesi 中转站 | mai | operatore anonimo, diluizione/sostituzione modello, log prompt senza contratto, chiusura improvvisa |
| SambaNova, Together, SiliconFlow, Bytez, Zhipu, HuggingFace inference | scartati/inventario | free tier assente/insufficiente o non verificato EU/no-carta alla review 2026-12-23 (chiavi storiche presenti, non in pool) |
| Jules, Vertex Express, Kimi (saldo zero), Alibaba Singapore, redteam-qwen-free-api, Aion, Modal, Upstage, Replicate | scartati | trial/credito, eleggibilità o privacy non conformi alla review |
| APInex | excluded | top-up, operatore/prezzi anomali |
| MForege | excluded | duplicato, maturità limitata |
| OneAI | blocked | audit identità/termini/upstream prima di qualsiasi spesa |
| Janus / Prometheus / OpenCode | blocked/observe | pattern cooldown/failover o agente separato, non provider CodeWhale |
| Meta Model API | no free | nessun free tier/credito dimostrato; budget Muse/Meta AI non trasferibile come API |
| Neon / B2 / Render cloud | rimandati | solo bisogno nominato (DB/storage/hosting), registrazione operator |
| LLM.kiwi, SEA-LION, BeatAPI, NLP Cloud, SiliconFlow intl | observe | opachi/POC/1RPM/throughput/credito una tantum doc237 |
| Kado, Logfare, Tubinga/Dartmouth/UNC, iFlytek, SiliconFlow Cina | scartati | ads/spento/affiliazione/real-name Cina doc237-238 |
| DiffCI / Serena / Kokoro | blocked tecnici | FULL/UNSAFE telemetria; RAM 278MB > gate 250; Python/modello TTS da provare |

## 7. Regole operative riassunte

- Free/trial/anonimi: solo PUBLIC (Kilo/Pollinations solo pubblicabile);
  INTERNAL solo locale/deterministico o pay operator; SECRET mai
  web/free/skill/modello.
- Registrazioni solo operator, senza carta, eleggibilità EU/IT verificata
  su fonti ufficiali prima della chiave.
- Promozione shadow → uso normale solo per cella: outcome appaiati,
  beneficio mediano ≥10%, qualità/latenza/turni senza regressione,
  zero critici, gate operator. Celle promosse: PUBLIC evidence+skeleton,
  INTERNAL complex discovery (eccezione latenza assoluta 1,4ms).
- Passport TTL/breaker/ledger unico governano quota, scadenza
  (Inferway pack 2027-01-25, Regolo trial 30g) e declassamento.

- Documento tenuto aggiornato (Fase235): manutenzione daily 04:30,
  check locale zero-token `scripts/fang-provider-doc`, fingerprint
  sorgenti, scadenze/TTL/chiavi-per-nome, alert deduplicati fuori repo;
  blocco generato sotto aggiornato solo a cambiamento materiale,
  tabelle riviste con evidenza e commit. Dettaglio doc235.

<!-- provider-doc-maintenance:begin -->
## Stato manutenzione documento (generato, Fase235)

Aggiornato dalla manutenzione daily solo quando cambia qualcosa
di materiale. Alert completi nello stato fuori repo e nel log
manutenzione; tabelle sopra riviste con evidenza, mai auto-paid.

| Voce | Stato |
|---|---|
| Scadenza Inferway pack regalo 20M | 2027-01-25 (<=30d) |
| Scadenza Agnes Flash $0 promo | 2026-12-31 (<=7d) |
| Trial Regolo | not_started |
| Chiave AGNES_API_KEY (solo nome) | missing |
| Chiave BASETEN_API_KEY (solo nome) | present |
| Chiave FREEINFERENCE_API_KEY (solo nome) | missing |
| Chiave MERKIUM_API_KEY (solo nome) | missing |
| Chiave MIXLAYER_API_KEY (solo nome) | missing |
| Chiave MUNITO_API_KEY (solo nome) | present |
| Chiave NOVAI_API_KEY (solo nome) | missing |
| Chiave OPENTYPHOON_API_KEY (solo nome) | missing |
| Chiave PLUGSKY_API_KEY (solo nome) | missing |
| Chiave RAON_API_KEY (solo nome) | missing |
| Chiave REGOLO_API_KEY (solo nome) | missing |
| Chiave ZHIPU_BIGMODEL_API_KEY (solo nome) | missing |
| Passport scaduti | 0 |
| Passport in scadenza | 0 |
| verified_on da rivedere | 0 |
| Fingerprint sorgenti | 0104335bc5a2 |
| Alert attivi | deadline-soon:agnes-promo:<=7d, deadline-soon:inferway-pack-20m:<=30d, doc-sources-changed, key-missing:AGNES_API_KEY, key-missing:FREEINFERENCE_API_KEY, key-missing:MERKIUM_API_KEY, key-missing:MIXLAYER_API_KEY, key-missing:NOVAI_API_KEY, key-missing:OPENTYPHOON_API_KEY, key-missing:PLUGSKY_API_KEY, key-missing:RAON_API_KEY, key-missing:REGOLO_API_KEY, key-missing:ZHIPU_BIGMODEL_API_KEY, regolo-trial-not-started, unknown:axle-wolfram-quota, unknown:baseten-saldo-budget, unknown:manus-credit-usage |
<!-- provider-doc-maintenance:end -->
