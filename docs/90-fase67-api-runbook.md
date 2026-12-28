# Fase67 — API funzionanti, routing e runbook (2026-12-24)

Fonte config: `config/free-pool.toml`; evidenze docs81-89. Segreti solo per
nome env, mai valori. Classi: PUBLIC remoto ammesso, INTERNAL solo locale/
provider ammessi sanitizzato, SECRET mai remoto/log. Trial = public-only,
non produzione. Default CodeWhale `deepseek-v4-pro` invariato; saldo DeepSeek
esaurito al 2026-12-24, ricarica decisione operator.

## Provider e uso

| Provider | Uso attuale | Limiti noti | Classe | Fallback |
|---|---|---|---|---|
| DeepSeek Pro | main CodeWhale privato/complesso | saldo esaurito, paid | INTERNAL ammesso | stop/gate operator, mai free con dati privati |
| OpenRouter free | emergency/public-second-opinion, proxy smoke | 20 RPM/50 RPD config | PUBLIC | NVIDIA/ZAI/Cohere |
| NVIDIA Lightning | code-public-fast/public-second-opinion | trial/prototyping, circa 40 RPM | PUBLIC | ZAI/Groq/Cloudflare |
| ZAI glm-4.6v-flash | vision/code/emergency, provider nativo free | 429 overload/rate-limit, latenza variabile | PUBLIC | OpenRouter/NVIDIA |
| Gemini | provider nativo emergenza smoke 200 | quota free variabile | PUBLIC finche privacy non verificata | OpenRouter |
| Groq | maintenance/guard/STT Whisper | 10 RPM/100 RPD, contesto 7000 config | PUBLIC | OVH/Cloudflare maintenance |
| Cloudflare Workers AI | maintenance, embed bge-m3 shadow fallback | 10000 Neurons/giorno dichiarati, DNS/transport fragile | PUBLIC | Cohere embed shadow, FTS5 |
| Cohere trial | chat public, embed shadow primario, rerank | trial, rerank 429 quota/min | PUBLIC | Cloudflare embed, FTS5 |
| OVH anonimo | maintenance/guard/second-opinion | 2 RPM, 429/transport frequenti | PUBLIC | Groq/Cloudflare |
| Tavily | search public, skill opt-in | circa 1000 crediti/mese | PUBLIC | Context7/docs locali |
| Context7 | docs librerie public | circa 1000 call/mese | PUBLIC | docs locali/FTS5 |
| Ollama locale | tiny task locali | modelli piccoli, non CodeWhale | INTERNAL locale | FTS5/script deterministici |
| FTS5 | retrieval default locale | lessicale, Recall@5 0.870 shadow holdout | INTERNAL locale | embed shadow PUBLIC |

Scartate/inventario: SambaNova/Together/SiliconFlow/Bytez/Zhipu/HF inference/
Jules/Vertex Express/LongCat/GitHub token/Kimi saldo zero/BluesMinds riserva.
Dettaglio e riattivazione: `docs/REGISTRO-SCARTI.md`.

## Routing

- Privato/complesso/tool lunghi: DeepSeek Pro; saldo zero = stop o lavoro
  locale/Muse, mai downgrade free con INTERNAL/SECRET.
- Public breve: alias `code-public-fast`, `review-public`, `vision-public`,
  `emergency-public`, `public-second-opinion`; scored order solo shadow
  opt-in Fase64, default ordine config.
- Manutenzione: daily only, alias maintenance OVH/Groq/Cloudflare, solo free,
  `paid_fallback=false`; DNS/quota = skip+log.
- Retrieval: FTS5 default; embed shadow Cohere primario/Cloudflare fallback
  PUBLIC con cache hash+classe+modello e ledger; rerank secondario quota.
- Proxy OpenAI-compatibile: shadow loopback on-demand Fase65, header public
  obbligatorio, NO live/default senza A/B e gate operator.
- MCP Free Router: chat/search/docs/STT/guard/health, SECRET rifiutato,
  STT public; meta-router shadow, gate prima cache, niente primo-tool fallback.
- Osservabilita: `scripts/fang-observability [--json]`, ledger metadati,
  alert quota/success/outcome/breaker; nessun monitor frequente nuovo.

## Runbook guasti

1. Provider 401: verificare nome env presente nella fonte segreti, non valore
   in chat/log; chiave scaduta = operator sostituisce, breaker/alias successivo.
2. 429/quota: rispettare breaker, cache, ridurre batch, provider successivo
   public; mai multi-account/rotazione per eludere quote.
3. DNS/transport maintenance: skip run, zero paid fallback, controllare rete
   EXT/Tailscale; niente router apply senza backup/operator presente/daytime.
4. DeepSeek saldo zero: CodeWhale Pro fermo; free public-only o ricarica
   operator; default non cambiare silenziosamente.
5. Stream caduto/outcome_unknown: verificare git/LIVE/receipts prima retry;
   mai retry loop, mai duplicare commit/side-effect.
6. local-host irraggiungibile: distinguere suspend/rete/Tailscale; power sempre
   acceso verificato Fase66, governor performance boot; niente failover auto.
7. Display nero dopo logind: non riavviare logind in sessione; GDM restart
   solo gate operator, CodeWhale headless separato.
8. Segreto sospetto in log/diff: stop, secret scan, non copiare valore,
   rotazione decisione operator con evidenza.
9. Rollback: flag shadow off, fermare proxy on-demand, revert commit fase,
   config backup hash; cancellazioni definitive solo operator.

## Coerenza

README/COESIONE aggiornati a Fasi59-66. Pinning DeepSeek doc separata,
esclusa dai commit finche operator decide. Push solo repo privato e gate operator.
