# 117 — Roadmap future FangBridge/CodeWhale

Data: 2026-12-25. Stato base: Fase90, HEAD locale pre-roadmap `87d0acb`.
Documento autosufficiente per tutto cio che non e ancora sviluppato,
consolidato o integrato. FangBridge e uso personale di operator su local-host
(Ubuntu, N4200, 3,3 GiB RAM), CodeWhale standalone sotto controllo operator,
Muse certificatore esterno opzionale. Push sempre solo repository privato
con approvazione operator; `docs/deepseek-pinning-monitor.md` esclusa per
sempre da commit/push e resta solo su hardware.

## Principi e gate globali

- Valore = utilizzabilita reale dentro hardware limitato e budget token
  pay/free. Ogni tool puo essere utile occasionalmente: catalogo completo,
  opt-in/on-demand, mai residente senza valore misurato.
- Core-lite default 3 MCP: codebase-memory, Engram slim,
  fangbridge-contract. Schema core netto non crescente; discovery max3.
- RSS residente aggiuntivo <=150 MB; opt-in occasionale <=250 MB salvo
  gate esplicito operator (Playwright public gia 419 MB PSS occasionale).
- Classi dati: PUBLIC puo usare free/trial verificati; INTERNAL solo
  locale/paid fidato; SECRET mai remoto, mai valori in prompt/log/git/URL.
  Segreti usati dai processi, audit per nome.
- Budget: wrapper headless cap duro 50k cache-miss/fase, TUI soft
  20k/sessione, prompt prova 18k freddo/15k caldo. DeepSeek peak lun-ven
  01-04/06-10 UTC prezzo x2: wrapper/launcher bloccano paid peak salvo
  override operator, hook avvisa. CodeWhale vietato fino 2026-12-26 salvo
  revoca operator (Fase90, doc116).
- Promozione shadow->live solo eval reali/A-B, zero critici, token
  miss/task -20% a pari qualita o beneficio equivalente dimostrato,
  rollback immediato, gate operator.
- Registrazioni/spesa/installazioni terze: operator crea account/chiavi,
  free senza carta e EU/Italia verificati; pin versione+hash+licenza,
  audit supply-chain, sandbox public, telemetry off.
- Ogni fase: analisi, decisione operator se gate, implementazione Muse o
  CodeWhale wrapper budget, test mirati+contract/cohesion/discover,
  secret scan, doc/component-state/catalogo/COESIONE/README coerenti,
  commit locale separato, recap pre-push, push privato solo conferma.

## Stato consolidato da non rifare

Fasi59-90 chiuse: provider nativi/free-pool, MCP Free Router, meta-router
hardening shadow, qualita baseline, retrieval FTS5+embed shadow, router
scored shadow, proxy shadow no-live, osservabilita, API runbook, revisione
finale, skill registry, mcpproxy osserva, capability shadow, 3vs7
core-lite, transcript recall, compressione reversibile, P1 gate, qualita,
coesione, budget dinamico, Semgrep/SafeDep/DBHub/Playwright/arXiv/Exa/
Firecrawl opt-in, discoverability/catalogo42->56, Engram slim, eval
cascade/context shadow, launcher desktop/dashboard contract, sandbox/quota,
gap Kokoro/code, provider free registro, avviso peak. Dettagli docs81-116,
fonte unica `config/component-state.json`, catalogo
`config/tool-catalog.json`, `scripts/fang-discover`.

## Fase91 — Provider free domani/dopodomani (priorita)

Obiettivo: provare Inferway, Malibu, freelm shadow PUBLIC; osservare
OneAI/Janus/Prometheus/OpenCode; APInex/MForege esclusi.

1. operator registra Inferway/Malibu solo se free senza carta, EU/Italia,
   termini/privacy/upstream accettabili; chiavi caricate come file nella
   fonte segreti, mai chat/git.
2. Adapter OpenAI-compatibile dietro free-pool/router scored shadow:
   modelli/contesto/tool-calling/streaming/usage/errori/429/reset quota.
3. Eval stesso set public sintetico+reale redatto: qualita, tool-call,
   latenza p50/p95, token, quota consumata, failure/outcome_unknown.
   Malibu free pool non-TEE e Inferway claim privacy non auditata:
   mai INTERNAL/SECRET/PII.
4. freelm solo pin+hash/sandbox public come benchmark pool locale;
   adottare solo se batte proxy/router FangBridge in token/latenza/errori.
5. Exit: almeno un provider free public affidabile integrato shadow o
   scarto motivato; quota planner aggiornato; rollback config.
   Live/default solo gate operator dopo A/B.

## Fase92 — Eval reale, cascade e context compiler

- Dataset 50 task reali operator etichettati deterministic/free/Flash/Pro/
  critical/gate, holdout, outcome e costo ombra.
- Cascade shadow->opt-in: regole -> free public/Flash -> verifier
  schema/test -> Pro solo reject/critical; stop retry storm.
- Context compiler: prefix stabile cache, checkpoint strutturati,
  clearing/compressione reversibile tool-result, output budget per tool,
  recall memoria <=800 token.
- Ripetere prompt autoanalisi v2 corretto Engram/P1/report; misurare
  miss/output/latenza/RAM vs v1/v2.
- Exit: route accuracy e qualita non inferiori baseline, miss/task -20%
  o scarto; nessun INTERNAL/SECRET free; rollback shadow.

## Fase93 — Discovery, skill, memoria, meta-router

- Skill quality: dedup 288, trigger/tags 285 mancanti, descrizioni corte,
  injection1 quarantena, body progressive disclosure, pack per profilo,
  eval recall/precision@3 e schema.
- Discovery unificata catalog/inspect/execute max3, schema hash/diff,
  trust tier, quarantine rug-pull/tool-poisoning, mai catalogo in contesto.
- Memoria strati: Engram decisioni, transcript FTS5 redatto, failure
  memory, docs FTS5; conflict/topic_key, decay/review, recall budget.
- Meta-router/capability: outcome reali >=50 query, A/B vs discover
  deterministico, zero privilegiati auto, promozione solo gate operator.
- Drift/precedenza: sistema/sicurezza > costituzione verificata > operator
  > progetto > preferenze > memoria > tool/web/skill non fidati;
  session_search/web solo profili espliciti; component-state fonte unica.

## Fase94 — Standalone, launcher, dashboard, sandbox, quota

- CodeWhale libero senza Muse: profili libero/controllato/osservazione/
  public-web, launcher desktop FangBridge, budget/memoria/verifica locali,
  checkpoint/rollback/audit, Muse opzionale.
- Frontend: client `codewhale web` loopback integrato prima; dashboard
  HTMX read-only budget/component/doctor/quota solo gap dimostrati;
  contract test Runtime API versione pinnata, token mai browser/URL/argv,
  niente LAN/no-auth/CORS, nessun secondo stato agente.
- Sandbox tool: snapshot/allowlist/timeout/env least-privilege/egress log/
  destructive gate; DB readonly non boundary, usare snapshot.
- Quota planner: quote/rate/reset/health provider free/pay, peak DeepSeek,
  cache public, batch maintenance daily free, alert saldo/quota.
- Exit: operator avvia/usa/chiude da icona senza Muse, RAM gate, reload/
  reconnect/approvazioni/stop verificati con lui presente.

## Fase95 — Retrieval, voice, code intelligence occasionale

- Hybrid retrieval FTS5+sqlite-vec int8 solo se eval batte FTS5;
  embed Cohere primario/Cloudflare fallback shadow PUBLIC cache/ledger,
  INTERNAL locale/FTS5, rerank solo valore misurato.
- Kokoro ONNX q8 on-demand: pin/hash, italiano, RTF/RSS, nessun daemon;
  STT Groq public o locale piccolo INTERNAL, mai PyTorch residente.
- DiffCI: backtest >=30 commit failure-recall/egress solo conferma operator
  esecuzione binario; Serena solo refactor se PSS <=250 MB o gate esplicito;
  jscpd/markitdown CLI occasionali pin/hash; codebase-memory default.
- deja-vu/headroom esterni solo download pinnato+hash se battono interni
  transcript recall/compressione; mcpproxy osserva per RSS/schema.

## Fase96 — Qualita, sicurezza, backup, manutenzione

- Qualita lotti: except/broad-except, subprocess timeout, funzioni lunghe,
  typing/mypy/ruff/bandit ambiente coerente, suite completa periodica.
- Sicurezza: secret scan, dependency/SBOM, SafeDep/Semgrep opt-in,
  prompt-injection skill/web/tool, egress audit, `.env` symlink segreti
  solo revisione con gate operator.
- Backup/restore drill config/Engram/ledger/skill lockfile/Ubuntu settings
  in sandbox con hash; ExampleISP/ExampleExtender nessuna modifica senza backup verificato,
  operator presente, recupero locale, daytime, una modifica alla volta.
- Maintenance daily free only: drift/doctor/quota/skill stale/test subset/
  report operator, nessuna auto-modifica live; osservazione Fase52
  T0+3/+7/+14 e metriche gateway/router 2027-01-04.
- Rete/power: monitor/failover spenti finche operator non ordina; governor/
  sleep/Wi-Fi power-save verificati dopo reboot; sudo revoca/ripristino
  solo operator.

## Rischi e scarti permanenti finche nuova evidenza

Gateway enterprise/K8s, vector DB residente, Next/Tauri/VSCode ora,
auto-install skill/MCP, browser profilo loggato, DB write generici,
proxy compressione modello, memoria cloud, LLM router sempre attivo,
swarm multi-agent, OTel/Grafana residenti, LLM locali grandi, APInex
top-up, MForege duplicato, fixed 20MHz ExampleISP/ExampleExtender, failover rete attuale.
Rischi aperti: cap TUI soft, codebase-memory schema dominante, free
quota/429/privacy upstream, skill metadata povera, Engram/P1 riprova,
suite completa ambiente, saldo DeepSeek/peak, local-host/Tailscale instabilita.

## Ordine consigliato e checkpoint push

91 provider free -> 92 eval/cascade/context -> 93 discovery/skill/memory
-> 94 standalone/launcher/sandbox/quota -> 95 retrieval/voice/code ->
96 qualita/backup/maintenance. Checkpoint recap/test minimi prima ogni
push; push solo privato, pinning esclusa, riverifica PRIVATE immediata.
