# 136 — Integrazione lazy CodeWhale-FangBridge + RAM manager

Data 2026-12-25. operator: analisi preliminare omnia, lazy intelligente
dinamico, selezione core-lite/core-live/shadow/opt-in uno alla volta anche
per componente da prompt utente o LLM orchestrator, prova integrazione;
RAM gate molto piu' alto e RAM manager per tutto il progetto.
Push non eseguito; pinning esclusa; prototipi shadow dry-run.

## Verdetto

**Lazy intelligente dinamico: SI', ed e' la direzione corretta**, ma non
come "LLM carica cio' che vuole". Architettura corretta:

`bisogno utente/LLM -> proposta id catalogo curato -> admission
deterministica (stato, classe dati, trust, RAM dinamica, schema, budget,
concorrenza, gate operator) -> caricamento uno alla volta -> unload ->
outcome`.

**Selezione per componente: possibile e fattibile** per CLI/librerie
one-shot, skill progressive, provider/memoria on-demand e shadow eval.
**Non dimostrato/vero** per attach MCP mid-session in CodeWhale 0.10.5:
profili MCP si applicano a `mcp.json` e richiedono restart; `codewhale mcp
enable/disable/add` modifica config, `mcp connect` dichiara di non
attaccarsi a sessione running. MCP `list_changed` puo' aggiornare tool di
un server gia' connesso se client/server lo supportano, ma non e' prova
che CodeWhale aggiunga server/tool a sessione attiva ne' che il modello li
veda senza nuovo turno/restart.

Terminologia: "core-live" non deve significare tutto live residente.
L0 core-lite MCP residente; L1 live CLI/libreria on-demand; L2 shadow;
L3 opt-in; L4 blocked/excluded.

## Stato reale dimostrato su local-host

- HEAD pre-prototipo `3b998b5`, 18 ahead origin, pinning unica dirty.
- CodeWhale 0.10.5, default Pro, instructions unica 3.432 char pre-doc136,
  hooks message_submit/tool_call_before/turn_end/budget, core-lite MCP:
  codebase-memory 14 tool, Engram 2, fangbridge-contract 3.
- Schema catalogo core 3.472 token stimati; JSON tool list misurata
  codebase-memory dominante. Core7 storico: 49 tool, ~6.206 token schema,
  startup sum 2.729ms vs core-lite 18 tool/~3.401/804ms.
- Catalogo pre-prototipo 73: live21 opt-in29 shadow8 blocked11 excluded4;
  componenti59. Profili MCP: core7, coding24, memoria7, web9,
  matematica6, proattivo12, nicchia14, privilegiato19, telefono2.
  `fang-mcp-profile apply` backup600 + "restart CodeWhale".
- Discover max3 gate RAM/schema/classe, intent 18 categorie/negazioni/hash,
  skill registry max3, meta-router shadow, policy fail-closed, budget
  wrapper/peak, outcome ledger. Gia' lazy parziale: mancano self-model
  unico, admission per componente esplicita e RAM dinamica.
- CodeWhale ha nativamente `execute_tools` + `tool_search` deferred
  (dimostrato in prova): in ask/plan shell non esposto, modello ha cercato
  shell/bash e consumato budget tool; in full-access bash esposto e batch
  eseguito. Quindi discovery nativa esiste ma va guidata da istruzioni/
  selector, altrimenti spreca turni.

## Ricerca esterna: cosa e' dimostrato vs claim

- MCP spec: tool model-controlled, `tools/list`+`tools/call`,
  `listChanged` SHOULD notificare, client ri-lista; annotation untrusted.
  https://modelcontextprotocol.io/specification/2025-06-18/server/tools
  Draft: ordine deterministico, no variazione per-connection/side-effect,
  subscription stream. https://modelcontextprotocol.io/specification/draft/server/tools
  Derivato: list_changed = invalidazione/hash/quarantena, non ammissione.
- Anthropic Tool Search/defer_loading e Skills progressive disclosure:
  core 3-5 non-deferred, definizioni cercate espanse, metadata skill
  ~100 token, corpo <5k al trigger.
  https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool
  https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview
  Claim vendor token/accuratezza non trasferibili a DeepSeek/FangBridge.
  Limite: defer_loading Anthropic riduce contesto, non invio definizioni/RAM.
- OpenAI tool_search Responses: defer funzioni/namespace/MCP, hosted o
  client-executed; client mode per permessi/stato app, namespace <10.
  https://developers.openai.com/api/docs/guides/tools-tool-search
  Derivato: FangBridge deve implementare client-side equivalente; vantaggio
  locale: evita anche spawn processo e invio schema.
- Context engineering: contesto finito, attention budget/context rot,
  retrieval just-in-time/progressive disclosure, tool set gonfiati failure.
  https://www.anthropic.com/research/effective-context-engineering-for-ai-agents
- Sicurezza: Invariant Labs tool poisoning/rug pull/shadowing dimostrati;
  description server non fidate possono farsi selezionare o alterare tool
  fidati. https://invariantlabs.ai/blog/mcp-security-notification
  OWASP: difesa architetturale, policy deterministica, least privilege.
  https://genai.owasp.org/llm2026/llm012026-prompt-injection/
  MCP local server security: stdio = processo utente, non sandbox, trust
  cumulativo, roster piccolo/pin/isolamento.
  https://modelcontextprotocol.io/docs/draft/tutorials/security/local-server-security

Conclusione ricerca: catalogo fuori contesto, indice metadata curati
BM25/regex locale (73 record, niente embedding residente), shortlist max3,
definizioni complete solo dopo admission, append in coda/nuovo turno per
cache, hash pin descrizioni/schema.

## Architetture valutate

| Architettura | Verdetto |
|---|---|
| Mega-prompt tutto catalogo | Scartata: token, context rot, poisoning, drift |
| Core7 residente | Opt-in temporaneo: schema/startup/RAM, non default |
| Core-lite3 + discover CLI | Base live corretta, da formalizzare |
| Profili statici MCP | Utili per sessioni tematiche, restart, troppo grossolani |
| Lazy MCP gateway/proxy residente | Shadow futuro: mcpproxy-go RSS/schema FAIL, policy duplicata |
| Dynamic MCP add/remove mid-session | Non provato CodeWhale; config+restart dimostrato |
| Subagent specializzati | Solo task indipendenti, costo contesto/RAM, max2 |
| Skill progressive disclosure | Si': metadata indice locale, corpo solo scelto |
| Self-model generato + capability card | Si': identita' operativa verificabile compatta |
| LLM proposer + admission deterministica | Raccomandata: LLM propone id, FangBridge dispone |

## Integrazione completa progettata

Livelli: L0 identity/core-lite; L1 live on-demand; L2 shadow eval;
L3 opt-in one-shot/profilo restart; L4 blocked/excluded gate.
Capability card unica da catalogo curato: id, livello/stato/kind, when,
comando esatto, classi dati, costo, RAM PSS stimata/misurata, schema token,
gate, doc, hash/version, ultimo outcome. Mai description libera server
nell'indice di selezione.

Flusso: intent/negazioni + discover max3 oppure LLM propone id; admission
controlla stato/classe/trust/privilegi/RAM dinamica/schema cumulativo/
concorrenza/budget peak; carica uno alla volta (CLI one-shot, skill body,
provider public, memoria bounded, shadow eval, profilo MCP solo restart);
timeout/reap; unload; outcome ledger privacy-safe. Fallback core-lite,
mai allargamento silenzioso. Cache chiave include catalog/component/
policy/intent version hash. Standalone senza Muse: tutto locale CLI/
hook/launcher, guardrail operator configurabili.

Roadmap exit: (1) self-model/selector shadow [prototipo doc136];
(2) outcome reali >=25/variante recall/precisione/token/RAM; (3) hook
inietta shortlist ammessa max3 senza description non ammesse; (4) executor
one-shot bounded systemd scope; (5) gateway MCP lazy solo se batte CLI su
schema/RSS/latenza/outcome e gate operator.

## RAM: misura reale e gate

Misura 2026-12-25 ~17:13 CET: RAM totale 3.420MB, MemAvailable
~1.874-1.899MB, free ~347-367MB, cache ~1.42-1.45GB, shmem169MB,
swap totale6.309MB usato455MB, zram2.5GB zstd data425MB compr118MB,
PSI memory avg10/60 =0. Load basso. cgroup v2 attivo, controller
cpu/memory/pids user slice, memory.current user@1000 ~1.31GB.
systemd-oomd active (pressure50%/15s) ed earlyoom active
(-m7 -s100, avoid codewhale/engram, prefer browser): gia' due killer,
RAM manager non deve aggiungerne un terzo cieco.

Processi: CodeWhale main RSS355MB (PSS non leggibile), extension-host
node PSS78-80MB, Engram bridge PSS~8MB, contract~6MB, codebase-memory
~6MB: albero core-lite >450MB RSS somma, quindi gate residente 250MB e'
gia' falso se applicato al core. GNOME shell PSS95MB, terminale89MB.
Storico: Playwright PSS419MB, Serena278MB, mcpproxy156MB,
Semgrep123-134MB, DBHub140MB, jscpd49MB, markitdown106MB, Chrome
renderer ~697MB in verifica frontend. RSS sovrastima shared; PSS metrica
preferita, USS private, MemAvailable include cache reclaimable.

**Gate 250MB: giusto per medium/residente/default, troppo basso come
tetto assoluto one-shot.** Con available~1.87GB e riserva615MB, budget
aggiuntivo dinamico ~1.259MB e' ragionevole per un solo heavy temporaneo,
se PSI bassa, swap non in thrashing, timeout/reap e nessun altro heavy.
Pericoloso se residente, concorrente, con Chrome/frontend pesante o PSI
alta: allora budget scende a 250-350MB o deny.

Policy proposta: resident core cap750MB PSS albero; light<=80 max3,
medium<=250 max2, heavy250-700 uno alla volta, xheavy700-1400 uno alla
volta e gate operator >900MB; hard cap singolo1400MB; riserva
max(512MB,18% totale); PSI some10>5/full10>1 cap250, PSI media x0.6;
swap usato>1GB cap350; reservation/commit/release ledger; forecast picco
da catalogo+outcome; preemption solo shadow/opt-in non critici, mai
CodeWhale/Engram/desktop; niente cache drop indiscriminato.

Progetti/librerie da usare, non reinventare: kernel cgroup v2 +
systemd resource control (`systemd-run --scope -p MemoryHigh= -p
MemoryMax= -p CPUQuota=`) enforcement futuro; PSI `/proc/pressure/memory`
segnale; systemd-oomd/earlyoom gia' presenti come ultima linea, coordinare
avoid/prefer; zram gia' attiva; psutil7.1 presente per snapshot/PSS se
serve, stdlib /proc basta prototipo; prlimit/ulimit solo guardrail grezzo;
nice/ionice priorita', non memoria. nohang/memavaild/Kubernetes/Docker
manager: non adottare ora, duplicano oomd/earlyoom o pesanti per uso
personale. Fonti: systemd resource-control MemoryHigh throttling/MemoryMax hard
https://www.freedesktop.org/software/systemd/man/254/systemd.resource-control.html ;
earlyoom MIT C ~2MiB RSS https://github.com/rfjakob/earlyoom ;
nohang MIT Python configurabile PSI/MemAvailable, overhead maggiore
http://github.com:443/hakavlad/nohang ; zram kernel compressed RAM swap
https://www.kernel.org/doc/html/v6.4/admin-guide/blockdev/zram.html .
Valutazione: usare kernel/systemd/PSI/zram/earlyoom+oomd gia' presenti;
nohang/memavaild duplicano killer/eviction e aggiungono daemon Python,
scartati ora; psutil presente ma stdlib /proc sufficiente; Docker/K8s
pattern solo concettuale reservation/limit, runtime pesante scartato.

## Prototipo implementato shadow

- `src/fangbridge/lazy_integration.py`: self-model generato fonti vive
  (catalogo/componenti/budget/istruzioni/mcp.json hash, HEAD, core MCP,
  conteggi L0-L4, regole/limiti) + selector plan dry-run.
- `scripts/fang-lazy-select self-model|plan`: prompt utente o
  `--proposer llm --request id,...`; LLM id sconosciuti negati; shadow
  admit_shadow_only; blocked/excluded/secret/heavy/privilegiati negati;
  profilo MCP mechanism restart; budget RAM dinamico+schema; uno alla volta.
- `src/fangbridge/ram_manager.py` + `scripts/fang-ram-manager
  status|plan|admit`: snapshot MemAvailable/PSI/swap/load, budget dinamico,
  classi/concorrenza/xheavy gate, enforcement futuro dichiarato.
- Catalogo/component-state: `lazy-integration` e `ram-manager` shadow;
  istruzioni core riga selector; cohesion docs80-136.
- Test offline Fase136 lazy+RAM: 8 passed. Esempi: available1874MB ->
  cap aggiuntivo1259MB; admit700MB heavy si', 1000MB xheavy deny senza
  gate operator; PSI alta cap250; swap>1GB cap350.

## Prova CodeWhale nuova sessione

Wrapper Flash low off-peak, budget minimo, nessun file modificato da
CodeWhale, segreti non letti:
1. Plan cap18k: miss11.279 output2.114, ~16.7s, costo stimato ~0.0031 USD.
   FAIL esecuzione: plan non ha eseguito shell, lettura statica, dichiarato.
2. Ask cap25k tool2: miss7.681 output3.066, 25.8s, costo ~0.0032 USD.
   FAIL shell: tool_search nativo cercato shell/bash, budget tool esaurito,
   nessun comando. Evidenza utile: discovery nativa va guidata.
3. Full-access read-only prompt cap25k tool6: miss7.725 output2.284,
   32.8s, costo ~0.0028 USD. PASS batch bash esatto: self-model
   catalogo74 live21 opt29 shadow9 blocked11 excluded4, L0=3 L1=18 L2=9
   L3=29 L4=15; arxiv admit_lazy_one_at_a_time RAM35/schema40;
   serena deny, meta-router admit_shadow_only, profile-matematica deny
   per budget cumulativo piano pre-RAM-dinamico. Limite: grep ha perso
   valori intent/mechanism profilo; risposta onesta su evidenza filtrata.
Baseline doc135 finale miss12.966/output2.492/~0.0036 USD: prova3 miss
-40% circa ma output simile e full-access; non prova promozione live.

## Gap/gate e push

Gap: attach MCP mid-session non provato; executor systemd scope non
attivato; PSS CodeWhale main non leggibile; outcome reali selector/RAM
insufficienti; hook shortlist non ancora inietta piano; gateway lazy non
adottato; xheavy/heavy reali da misurare picco/PSI/swap con operator.
Promozione shadow->live solo outcome/A-B, zero critici, gate operator.

Preparazione push aggiornata dopo commit locale doc136: ahead origin
da recap, pinning esclusa, verifica PRIVATE gia' fatta primo push non
ripetuta. Push solo conferma operator dopo recap.
