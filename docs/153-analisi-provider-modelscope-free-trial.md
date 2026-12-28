# 153 — Analisi provider ModelScope, free tier e crediti trial

Data: 2026-12-26. Solo analisi: nessuna registrazione, chiave, spesa o configurazione.
Verifica su fonti ufficiali dei provider e documentazione CodeWhale. `local-host`
irraggiungibile via SSH durante questa analisi: provider nativo ModelScope
confermato da docs CodeWhale ufficiali, non riverificato live su CodeWhale
0.10.5 locale.

## Regole applicate

- Registrazione solo operator, solo senza carta/metodo di pagamento, eleggibilità
  EU/Italia da verificare prima.
- Free/trial = classe dati **PUBLIC only**. Mai INTERNAL, SECRET, PII,
  manutenzione o codice privato, anche con claim ZDR/no-training: i termini
  trial/preview/contributor restano più deboli del default paid.
- Default operator invariato: DeepSeek V4 Pro diretto; Flash explore internal;
  free solo explore/second-opinion PUBLIC con budget/outcome.
- Un provider senza consumer nominato è inventario, non integrazione.
  Priorità già registrata Fase89/91: Inferway 1,5M token-equiv/giorno claim,
  Malibu 1M/giorno claim non-TEE, freelm benchmark. Nessun nuovo provider
  deve saltare questa coda senza beneficio misurato.

## Correzioni decisive al documento

1. **ModelScope non è più 2.000 richieste/giorno**: quota Magicube
   ~250/giorno con binding Alibaba, costo 0,5/1/2 per chiamata
   light/standard/flagship, non cumulabile, concurrency essenzialmente
   singola, free non-commerciale senza SLA. Provider nativo CodeWhale
   confermato (`modelscope`, `MODELSCOPE_API_KEY`,
   `api-inference.modelscope.cn/v1`, Qwen3.5/3.8, DeepSeek V4, GLM),
   ma account richiede collegamento Alibaba Cloud con real-name
   verification: eleggibilità Italia senza carta/documenti sproporzionati
   **non dimostrata**. Privacy/retention/training/residency non garantite:
   PUBLIC only, endpoint `.cn`.
2. **Alibaba Model Studio Singapore**: 1M token/modello/90 giorni reale su
   modelli selezionati, tool/streaming/contesto ottimi, ma registrazione
   richiede metodo di pagamento e a quota esaurita passa a pay-as-you-go;
   `Free Quota Only` esiste ma off di default. **Scartato sotto regola
   no-card**, riaprire solo con deroga esplicita operator.
3. **redteam-qwen-free-api**: reverse API su cookie di sessione Tongyi,
   rischio ban, usage fake, tool calling non documentato. **Scarto
   definitivo**, mai shadow.
4. **OpenRouter**: già in uso. `:free` 20 RPM, 50/giorno, 1.000/giorno se
   acquisti lifetime ≥ ~9 USD; anche i fallimenti contano. Con saldo
   ~9,97 USD la domanda è l'acquistato lifetime, non il saldo: verificare
   `free_model_daily_requests` sulla chiave esistente, zero spese nuove.
   Privacy: default `data_collection: allow` può archiviare/addestrare;
   impostare deny, evitare modelli contributor, PUBLIC only.
5. **SambaNova**: free 20 richieste/giorno/modello Preview, carta assente =
   free, carta collegata = Developer paid da non fare. Evidenza locale più
   forte del claim: chiave nuova valida ma chat **402** su
   MiniMax/Gemma/gpt-oss e 503 GLM (REGISTRO-SCARTI 2026-12-23). Resta
   scartata per free-pool; retest solo se dashboard mostra crediti free
   attivi e smoke chat 200.
6. **Aion Labs**: carta di verifica obbligatoria, 20k token/giorno,
   modelli roleplay. **Scarto** per regola no-card e quota simbolica.
7. **Modal**: 30 USD/mese compute, ma Model APIs fatturate dal primo token
   dal 2026-09-01 e GPU richiede metodo di pagamento. **Scarto come LLM
   free**; observe solo sandbox GPU futuro con budget cap preventivo.
8. **OVH**: già free-pool, anonimo 2 RPM 429 frequenti, trial esaurito,
   modelli €0 richiedono progetto con metodo di pagamento. Mantenere solo
   allowlist €0 PUBLIC, nessun fallback paid.
9. **Venice**: free UI 10 prompt/giorno, API a crediti. **Observe/scartare
   free-pool**; welcome credit API non dimostrato.
10. **Scaleway**: 1M token, EU/GDPR/ZDR, tool/streaming: tecnicamente il
    migliore trial, ma uso senza carta non dimostrato e nessun hard-stop
    alla soglia, solo alert. **Observe** sotto no-card; candidato primo se
    operator deroga sulla carta con hard-cap FangBridge.
11. **Upstage**: nessun credito signup 10 USD nella pricing ufficiale;
    PAYG con carta, free/contributor può usare dati per training.
    **Scarto trial**, observe Solar qualità/prezzo.
12. **AI21**: trial 10 USD senza carta, docs dicono 3 mesi, Jamba 256K,
    tool calling ma streaming non con tools, output max 4.096, privacy
    trial debole. **Registrazione operator → shadow PUBLIC**, solo a ridosso
    del test per non bruciare la finestra.
13. **Baseten**: crediti nuovi workspace importo/scadenza non pubblicati,
    Model APIs OpenAI/ZDR, senza carta i modelli si disattivano a credito
    esaurito. **Registrazione esplorativa operator condizionata**: leggere
    saldo, nessuna carta, solo Model APIs, mai dedicated deployment.
14. **NVIDIA Build**: già noto/trial public ~40 RPM, solo
    testing/evaluation non produzione, termini consentono raccolta per
    migliorare modelli. **Shadow PUBLIC/eval only**, già nel perimetro.
    Lepton separato scartato.
15. **Replicate**: run gratuiti limitati non quantificati, API prediction
    non LLM OpenAI generale. **Scarto free-pool LLM**.
16. Avoid-list confermata: Together nessun trial, HF free nessun credito,
    DeepInfra/Hyperbolic claim non verificati o deposito con carta;
    Fireworks 1 USD reale ma troppo piccolo per integrazione dedicata.

## Classificazione

| Classe | Provider | Motivo |
|---|---|---|
| Shadow già attivo | OpenRouter free, OVH €0, NVIDIA eval | già integrati, PUBLIC, verificare fascia OpenRouter e allowlist OVH |
| Registrazione operator → shadow | AI21, Baseten condizionato | no-card, trial reale o da leggere, attivare a ridosso test |
| Observe | ModelScope, Scaleway, Venice, Fireworks | gate identità/carta/claim non dimostrato |
| Scartare | Alibaba Studio, redteam, Aion, Modal LLM, Upstage trial, Replicate LLM, SambaNova free-pool, Together/HF/DeepInfra/Hyperbolic/Lepton | carta, reverse-proxy, quota simbolica, claim falsi o evidenza locale 402 |

Priorità invariata: prima Inferway/Malibu registrazione operator Fase91 e
freelm A/B, poi AI21/Baseten se serve capacità trial PUBLIC aggiuntiva.
ModelScope solo se eleggibilità Italia real-name dimostrata senza carta:
valore vero provider nativo + Qwen grandi, rischio identità/privacy/churn.

## Esperimenti A/B minimi

Stesso protocollo Fase91/92, task PUBLIC identici, budget wrapper, outcome
ledger, nessun INTERNAL/SECRET:

1. Verifica zero-costo OpenRouter: fascia 50 vs 1.000/giorno da chiave
   esistente; impostare data_collection deny se operator approva.
2. AI21/Baseten post-registrazione operator: smoke chat, tool-call singola,
   streaming, latenza, quota header/saldo, stop a credito ignoto.
3. A/B contro OpenRouter free e Flash su 3 task PUBLIC: qualità operator
   0..1, miss/token, latenza, errori tool, costo 0 dichiarato o UNKNOWN.
4. Promozione solo ≥25 campioni validi/variante, 0 critici, qualità non
   inferiore, beneficio miss/task ≥20% o equivalente, gate operator.
   Trial a scadenza non diventa mai dipendenza strutturale del router.

## Fonti principali

- CodeWhale providers: https://github.com/codewhale-hq/Codewhale/blob/HEAD/docs/PROVIDERS.md
- ModelScope limits: https://modelscope.cn/docs/model-service/API-Inference/limits
- Alibaba free quota: https://docs.modelstudio.console.alibabacloud.com/en/model-studio/new-free-quota
- OpenRouter free: https://openrouter.ai/collections/free-models
- SambaNova rate limits: https://docs.sambanova.ai/docs/en/models/rate-limits
- Aion pricing: https://www.aionlabs.ai/pricing/
- Modal pricing: https://modal.com/pricing
- OVH AI Endpoints: https://docs.ovhcloud.com/en/guides/public-cloud/ai-machine-learning/ai-endpoints-getting-started
- Venice FAQ: https://venice.ai/faqs/all
- Scaleway: https://www.scaleway.com/en/pricing/model-as-a-service/
- AI21 trial: https://docs.ai21.com/docs/usage-cost
- Baseten billing: https://docs.baseten.co/organization/billing
- NVIDIA Build: https://build.nvidia.com/ibm
