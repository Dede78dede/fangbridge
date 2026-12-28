# 137 — Executor lazy+RAM shadow + recap integrazione CodeWhale

Data 2026-12-25. operator sceglie: integra executor lazy+RAM shadow.
Stato: implementato shadow/opt-in, nessuna promozione live/default,
nessun push, pinning `docs/deepseek-pinning-monitor.md` esclusa sempre,
nessun cambio OOM killer/power/router/sudo/monitor.

## Executor implementato

- `src/fangbridge/lazy_executor.py` + `scripts/fang-lazy-executor
  plan|run|status|shortlist`.
- Proposta: prompt utente, LLM orchestrator id catalogo, o router.
  Admission deterministica: stato, classe dati, trust/privilegi, RAM
  dinamica, schema, concorrenza, allowlist. LLM non inventa capability,
  non autorizza privilegiati, non passa command string libera.
- Allowlist esplicita CLI one-shot sicuri: discoverability,
  cohesion-check, observability, lazy-integration, ram-manager,
  arxiv/exa/firecrawl public, semgrep-local, jscpd, markitdown,
  gap-check, launcher-dashboard, sandbox-quota, discovery-quality,
  vnext-r8-e2e, freelm-pool --help. Argomenti argv singoli, path solo
  relativi dentro repo, niente shell.
- Negati: blocked/excluded, shadow non-infrastruttura (solo eval/plan),
  MCP/profili (restart dichiarato, non attach mid-session), core-lite
  gia in sessione, privilegiati, SECRET free/web, INTERNAL free,
  xheavy >900MB senza gate operator, fuori allowlist.
- RAM reservation atomica SQLite ledger 600 fuori repo
  (`~/.local/state/fangbridge/lazy-executor.sqlite3`): reserve ->
  commit pid -> release dopo reap; expiry; light max3, medium max2,
  heavy/xheavy uno alla volta; budget dinamico MemAvailable-riserva
  con penalita PSI/swap; hard cap singolo 1400MB.
- Enforcement: systemd user scope transient `--collect` con
  MemoryHigh=declared*1.25, MemoryMax=min(1400, declared*1.75),
  MemorySwapMax=64M, CPUQuota=150%, TasksMax=64, RuntimeMaxSec.
  Env runtime utente ripristinato se manca via sudo/SSH. Fallback
  bounded process-group se scope non disponibile: cap output 64KB,
  deadline monotonic, TERM/grace2s/KILL/reap. Timeout =
  `timeout_outcome_unknown`, nessun retry loop.
- Misure: PSI/swap/load pre/post, PSS/RSS process tree+cgroup procs,
  `memory.peak`/`memory.events` cgroup se leggibili prima che scope
  sparisca. Outcome ledger privacy-safe: hash task, componente,
  decisione/outcome, latenza, RAM dichiarata/picco, scope, PSI/swap/
  load; mai prompt/query/argomenti/output/segreti. Env figlio senza
  variabili KEY/TOKEN/SECRET/PASSWORD/AUTH/CREDENTIAL.
- Hook `message_submit`: shortlist lazy-executor shadow max3 solo
  componenti ammessi davvero, ~700 char; internal default, public solo
  ricerca esplicita arxiv/paper/web senza marker internal/secret;
  fallback discover Fase82. Istruzioni core compatte aggiornate,
  niente mega-prompt.
- Catalogo 76 (live21 opt-in29 shadow11 blocked11 excluded4),
  componenti 62 (live18 opt-in16 shadow11 blocked12 excluded5),
  cohesion docs80-137.

## Prove reali executor 2026-12-25

- Test offline Fase137+136: 14 passed (deny gate, xheavy, reservation
  heavy/release, synthetic light ledger600 privacy, timeout reap,
  shortlist, self-model/selector/RAM).
- Light reale `cohesion-check` via scope: eseguito, PSS peak14.1MB,
  memory.peak13.1MB, latency423ms; exit nonzero atteso prima doc137
  (findings doc137/COESIONE mancanti), poi cohesion deve tornare [].
- Medium sintetico 200MB scope: ok, memory.peak204.5MB, PSS204.2MB.
- Heavy sintetico 300MB e 500MB scope: ok, memory.peak304.7/505.5MB,
  PSS304.2/504.2MB, reservation released.
- Xheavy sintetico 1000MB: deny senza gate operator.
- Concorrenza: heavy500 in corso + secondo heavy500 = deny
  (budget dinamico + uno alla volta); primo ok e release.
- Timeout scope synthetic sleep5 timeout1: timeout_outcome_unknown,
  exit -15, latency1188ms, reservation released, reap verificato.
- Shortlist public arxiv/exa ammessi, native-web-search deny fuori
  allowlist; hook internal cohesion e public arxiv verificati.

## Prova CodeWhale nuova sessione

Wrapper Flash/low off-peak 2026-12-25 17:29 CET, cap18000 miss,
max3 turni/4 tool, full-access con prompt sola lettura repo:
input29513, cache-hit21248, cache-miss8265, output1193, reasoning569,
costo stimato ~0,0020 USD, 1 batch bash. PASS self-model catalogo76;
executor cohesion-check admit/executed/outcome ok scope
systemd-user-scope PSS10.8MB (memory.peak null su scope molto veloce);
serena-readonly BLOCKED deny rc3 non dispatchato; shortlist arxiv/exa
admit, native-web-search deny. CodeWhale dichiara core-lite live,
executor shadow non live, profili MCP restart. Nessun file repo
modificato da CodeWhale, segreti/.env non letti (warning symlink loop
secure-open noto). Non prova promozione live.

## Recap: sviluppato, integrato, utile/utilizzabile da CodeWhale

Legenda stato: live = in sessione o CLI live; opt-in = caricabile al
bisogno/restart; shadow = eval/plan, mai dichiarare live; blocked =
gate prima; excluded = non usare. Costo token = schema/contesto o
chiamate; RAM = catalogo/misura nota, non promessa.

| Area/componente | Sviluppato | Integrato dove | Stato | Come CodeWhale lo usa in nuova sessione | Evidenza test/uso reale | Token/RAM/schema/costo | Limiti/gate | Utile ora/futuro |
|---|---|---|---|---|---|---|---|---|
| Identita/self-model | self-model L0-L4 fonti vive hash | CLI lazy-select, istruzioni core, catalogo/component-state | shadow | `fang-lazy-select self-model`, poi selector/executor | doc136 PASS batch, test136 | JSON <4.5k char, RAM30MB, schema0 | modello/provider non self-visible | ora: orientamento; futuro: hook digest |
| Core-lite MCP | codebase-memory14, Engram2, contract3 | mcp.json, config CodeWhale, istruzioni | live | tool MCP diretti; Engram fallback CLI headless | doc128 Engram id689, contract61/61 | schema ~3.4k, albero >450MB RSS | codebase-memory schema dominante | ora: base sempre |
| Core-7/profili MCP | core/coding/memoria/web/matematica/proattivo/nicchia/telefono/privilegiato | mcp-profiles, fang-mcp-profile backup600 | opt-in | apply profilo + restart, ritorno core-lite | test 3vs7 doc95 | core7 schema6.2k startup2.7s, RAM180-250 | no attach mid-session; privilegiato gate | ora tematico; futuro lazy gateway solo se batte CLI |
| Discover/intent | intent18 negazioni/hash, discover max3 gate | CLI fang-discover, hook, selector | live | route bisogno prima di cercare a vuoto | doc82/120/136, negazione arxiv PASS | RAM30, schema0 CLI | recall dipende catalogo curato | ora centrale |
| Lazy selector | plan dry-run id LLM/prompt admission | CLI, istruzioni, catalogo | shadow | plan uno alla volta, poi executor se ammesso | test136, CodeWhale doc136 | RAM30 schema0 | dry-run non esegue | ora decisione; futuro outcome |
| Lazy executor | allowlist one-shot scope/reservation/outcome | CLI, hook shortlist, istruzioni, ledger600 | shadow | `fang-lazy-executor run --id X --data-class ...` | prove sopra light/medium/heavy/timeout/concorrenza | RAM30+tool, schema0, output cap8k display | allowlist stretta; shadow non default | ora utile controllato; futuro promozione outcome |
| RAM manager | budget dinamico PSI/swap/zram classi | CLI, selector/executor reservation | shadow | status/admit, executor automatico | cap1259-1400 idle, PSI/swap shrink test | RAM20 schema0 | PSS main non leggibile; doppio OOM killer gate | ora admission; futuro forecast picco |
| Budget/peak | wrapper hard cap, TUI soft, peak x2, ledger | config budget-policy, hook, launcher | live | wrapper headless Muse; TUI alert operator | Fase77/90/94 test, run reali | cap50k/fase, TUI20k soft | hard solo wrapper a usage osservato | ora essenziale |
| Policy/dispatch | PolicyEngine fail-closed unknown remote deny, gate call/llm/debate/recursive | src/meta-router, contract | live | trasparente: deny motivato, local operator full-access preservato | vNext R0/R1 test10 | RAM30 schema0 | specialist unknown puo servire allowlist | ora sicurezza |
| Intent/router legacy | tassonomia unica, src adapter, cache trust version | hook/meta/discover/src | live/shadow | hook intent, discover boost, meta shadow | R3 test16, Fase93 | RAM30-80, meta schema1200 shadow | meta-router non live | ora routing; futuro outcome |
| Meta-router/capability | propose/shadow decision, capability discovery | profilo opt-in/shadow, discover | shadow | solo proposta/eval, no dispatch live | 50 proposte outcome0 storico, shadow test | RAM40-80 schema fino1200 | promozione >=25/variante+gate | futuro se outcome batte baseline |
| Skill registry | 288 skill trigger derivati max3 injection guard | CLI, hook skill slice | shadow | search max3, carica solo scelta verificata | recall@3 1.0 eval10, Fase93 trigger | RAM40 schema148 circa | trigger poveri residui, skill terze non fidate | ora scoperta; futuro quality gate |
| Memoria Engram | save/search slim bounded | MCP core, CLI fallback | live | search mirata, save durevole no segreti | id689 save/search PASS | RAM40 schema300 catalogo | no secret; memoria non biografia | ora centrale |
| Memory storage/merge | owner layers, decay soft, retrieval budget/conflict, merge copy | CLI fang-memory-storage/merge, DB600 | live/opt-in | audit read-only; merge apply solo gate | merge copy86 insert integrity, reali intatti | RAM30-40 schema0 | apply/purge/transcript/vector gate | ora audit; futuro merge reale se beneficio |
| Transcript/compression | FTS5 recall redatto, compressione reversibile exact | CLI shadow | shadow | eval/plan, non ingestione reale automatica | hit@5 1.0, exact4/4 | RAM50 schema0 | deja-vu/headroom esterni blocked pin/hash | futuro contesto lungo |
| Retrieval embed | FTS5 INTERNAL, Cohere/Cloudflare embed PUBLIC shadow | CLI shadow, cache/ledger600 | shadow | FTS5 locale default; embed solo public eval | R@5 embed1.0 vs FTS5 .87 corpus | RAM60, free quota | INTERNAL/SECRET mai remoto | futuro hybrid se eval reale |
| Free-pool/router/gateway | free-first quota reservation retry circuit OpenAI/SSE | CLI/profilo opt-in, config | live/opt-in/shadow | public explore free, internal Flash/Pro | free-pool23, gateway R5, internal refusal PASS | RAM40-60, free quota/429 | provider free non sostituisce Pro lungo | ora risparmio public |
| Provider Inferway/Malibu/freelm | adapter/eval shadow PUBLIC, freelm isolato pin/hash | CLI provider-shadow/freelm, catalogo | blocked/opt-in | freelm --help/benchmark; Inferway/Malibu dopo registrazione operator | chiavi assenti, mock/eval ready | RAM40, quota dichiarata non verificata | registrazione operator, Malibu mai INTERNAL/PII | futuro free token |
| Outcome/A-B/eval cascade | ledger600 hash, A/B deterministico, cascade/context shadow | CLI fang-outcome-ab/eval-cascade | shadow | registra outcome, report; no promozione automatica | 11 run reali importati, eval31/31 | RAM40 schema0 | <25/variante, qualita/latenza storiche null | futuro promozione evidence |
| Hook runtime | message_submit intent/discover/shortlist, budget, audit bounded | hooks CodeWhale, hook_runtime | live | automatico fail-open max700 char shortlist | R6/Fase94/137 hook probe | RAM30-40, contesto <=900 char | hook non hard-stop TUI | ora steering leggero |
| Launcher/dashboard | codewhale web loopback profili, contract/dashboard JSON | desktop icona, CLI launcher | opt-in | operator doppio clic; CodeWhale status/dashboard read-only | operator frontend funziona doc128 | RAM30 launcher, web300 catalogo | misure RAM/reconnect con operator | ora uso umano |
| Sandbox/quota | profili osservazione/controllato/libero/public, quota planner | CLI fang-quota-plan, config | opt-in | quota/sandbox prima public/free | Fase87 test, internal mai free | RAM30 schema0 | non sandbox OS completo | ora guardrail |
| P1 public research | arXiv/Exa/Firecrawl keyless public | CLI opt-in, executor allowlist | opt-in | executor run public query | doc81/128 PASS | RAM35 schema0-40, free/keyless quota | solo PUBLIC, rate limit | ora ricerca |
| P1 code/security | Semgrep/SafeDep, DBHub snapshot, Playwright public | CLI opt-in isolati | opt-in | Semgrep executor arg path; altri CLI manuali opt-in | Semgrep/SafeDep/DBHub/Playwright doc128 | RAM140-419, schema0 CLI | Playwright heavy public; DBHub snapshot readonly | ora occasionale |
| jscpd/markitdown/freelm | clone detector, conversione locale, pool locale | CLI opt-in isolati pin/hash, executor jscpd/markitdown | opt-in | executor arg path relativo | RSS49/106MB, synthetic PASS | RAM40 catalogo, misura49-106 | semantic/OCR/Azure scartati | ora occasionale |
| DiffCI/Serena/Kokoro | backtest/read-only/voice wrapper | CLI blocked, catalogo | blocked | dichiara blocked, non inventa | DiffCI30/30 FULL/UNSAFE, Serena PSS278, Kokoro py<3.14 | RAM40-278 | gate operator/RAM/Python/modello | futuro solo gate superato |
| Packaging/CI/qualita | wheel, lock hash, SBOM, CI SHA, mypy109, leak scan | repo/CI, CLI e2e/leak/soak/restore | live | e2e-check executor, test mirati, cohesion | 80 test all-green doc135, mypy Success109 | RAM40-60 schema0 | CI remota solo dopo push | ora fiducia |
| Observability | ledger metadati alert quota/outcome/stale | CLI fang-observability, executor outcome | live | report giorni, status executor | Fase66/75, ledger600 | RAM40 schema0 | niente prompt/segreti nei log | ora diagnosi |
| OpenFang/WebUI/mcpproxy/Ollama | archivio, vecchia UI, gateway provato, modelli tiny | catalogo excluded | excluded | non usare come live/default | mcpproxy RSS/schema FAIL, Ollama tiny | RAM156-800 | riattivazione solo bisogno dimostrato | futuro archivio/pattern |

## Cosa CodeWhale vede in nuova sessione

Vede istruzioni core compatte, core-lite MCP live, hook shortlist
ammessa max3 quando pertinente, catalogo/component-state come fonti
stato, selector/executor/RAM come CLI shadow. Non vede tutto il
catalogo in contesto, non vede shadow/blocked come live, non puo
attachare MCP mid-session provato: profili richiedono restart.
Uso corretto: core-lite -> discover/shortlist -> selector plan ->
executor allowlist uno alla volta -> unload/outcome -> Engram save
solo decisione durevole. Fallback: resta core-lite, dichiara blocked.

## Gap/gate residui

Outcome reali executor/selector insufficienti per promozione live;
allowlist volutamente stretta; memory.peak scope molto veloce puo
mancare; PSS CodeWhale main non leggibile; doppio OOM killer
systemd-oomd+earlyoom da coordinare gate operator; attach MCP
mid-session non provato; provider free registrazione operator; DB merge
reale/purge/transcript/vector gate; DiffCI/Serena/Kokoro blocked;
CI remota dopo push. Push solo conferma operator, pinning esclusa.
