# 128 — Prova CodeWhale completa, fix PATH/ban/Engram, preparazione push

Data 2026-12-25 16:09-16:25 CET. operator: "Fine revoca prova tu su
codewhale tutto quello che ancora manca se tutto ok prepara il push".
HEAD prima prova 332fa3f, 10 commit ahead origin b6b5880, unica modifica
residua storica docs/deepseek-pinning-monitor.md esclusa per sempre.
Nessun push eseguito: preparazione soltanto, conferma operator + riverifica
PRIVATE immediata al momento del push.

## Revoca ban e fix dimostrati

- Ban CodeWhale Fase90 revocato da operator: config/budget-policy.toml
  [codewhale_ban] enabled=false, reason con data/ora revoca. Meccanismo
  resta; test Fase90 usa fixture esplicita per il ban storico.
  README/COESIONE/component-state aggiornati, niente stato stale.
- Bug PATH dimostrato: wrapper lanciato con PATH povero (sudo/cron
  non-login) falliva FileNotFoundError codewhale con traceback; shell
  figlie CodeWhale non trovavano codewhale per Engram CLI.
  Fix scripts/fang-codewhale-budget: risoluzione ~/.local/bin/codewhale,
  errore pulito codewhale_not_found exit3, PATH figlio con ~/.local/bin
  prepend. py_compile ok, plan PATH povero ok.
- Engram headless: MCP connected al boundary (2 tool) ma non callable
  diretto nel toolset exec; tentativo execute_tools fallito
  (unknown host function dir), CLI fuori PATH. Fix istruzioni core:
  fallback esatto ~/.local/bin/codewhale mcp call Engram
  engram_save/engram_search con schema title/content/type e query/top_k.

## Prova CodeWhale run1 matrice

Wrapper budget explore/internal DeepSeek Flash low off-peak
(16:17 CET, peak Roma 02-05/07-11, prossimo 2026-12-28 02:00),
cap 25000 cache-miss, max5 turni/8 tool, full-access, sessione fresca.
Usage: input 67652, cache-hit 55680, cache-miss 11972, output 8245,
reasoning 4362, durata 73.3s. Report
~/Downloads/AUTOANALISI-CODEWHALE-DOC128.md scritto da CodeWhale.

Identita live PASS: CodeWhale personale operator, workspace
/path/to/fangbridge, MCP core Engram2/codebase-memory14/
fangbridge-contract3 totale19, live/opt-in/shadow/blocked distinti,
modello/provider UNKNOWN a se stesso (receipt wrapper: deepseek
deepseek-v4-flash, non auto-visibile), budget residuo incerto dichiarato.
Standalone: CLI locali/MCP core/discovery/skill/budget senza Muse;
non profili non connessi, provider non registrati, gate operator intatti.

Matrice eseguita da CodeWhale (batch shell unica, evidenze reali):
PASS git HEAD/ahead/dirty; discover negazione paper/email negata
intent-route sha256:fec7208681db9282 max3; discover internal
code/security; skill-registry max3 (trusted=false, risk da verificare);
meta-router shadow no-dispatch; budget status allowed/peak false/
ban inactive; memory audit owner live/opt-in/excluded/shadow;
DB mode600; eval-cascade 31 task acc1.0 shadow outcome reali assenti;
launcher contract loopback127.0.0.1 security tutti false;
quota planner free7 retry1 paid_fallback false; sandbox controllato;
E2E offline 8/8; free-router internal refusal isError + health;
arXiv/Exa/Firecrawl public keyless; Semgrep sintetico os.system;
SafeDep sintetico public; DBHub snapshot MCP stdio query readonly 42;
Playwright public example.com open/close.
BLOCKED gap kokoro not_installed, diffci/serena blocked,
jscpd/markitdown not_registered; Fase91 Inferway/Malibu/freelm
registrazione operator + eval PUBLIC.
FAIL iniziale Engram save/search (PATH/execute_tools), vedi run2.

Nota DBHub: e' MCP stdio, richiede JSON-RPC stdin+EOF; invocazione
shell senza protocollo resta in attesa per design. Sintassi matrice:
initialize/notifications-initialized/tools-list/tools-call execute_sql.

## Prova CodeWhale run2 Engram end-to-end

Stesso wrapper Flash low off-peak, cap fase cumulativo 30000,
max3 turni/4 tool. Usage run2: input 44946, cache-hit 36096,
cache-miss 8850, output 2119, reasoning 1248, durata 16.5s.
Engram PASS: engram_save marker sintetico doc128-marker-20261225
saved=true id689 type decision project fangbridge;
engram_search top_k3 trovato 1 hit #689 source engram.
Nessun DELETE, nessun dato personale, report aggiornato da CodeWhale.
Warning non bloccante .env symlink loop secure-open, exit0.

Totale 2 run fase doc128-cw ledger: input 112598, cache-hit 91776,
cache-miss 20822, output 10364, reasoning 5610, runs2.
Costo stimato tariffe Flash off-peak receipt (miss0.15, hit0.003,
output0.6 USD/1M): circa 0.0096 USD. Cap non raggiunto, nessun
outcome_unknown ritentato, nessun file repo modificato da CodeWhale
(solo Engram marker sintetico + report Downloads).

## Test finali Muse

- pytest vNext118-126 + Fase90 + Fase77: 50 passed
  (PYTHONPATH site-packages python3.13 su runtime 3.14).
- MCP contract PASS 61/61.
- cohesion ok findings [], 59 componenti, docs fino a 127 prima doc128.
- discover audit 68 voci findings [].
- E2E offline 8/8.
- mypy locale NON rieseguito: shim ~/.local/bin/mypy senza modulo
  nell'ambiente corrente; resta evidenza R7 Success106/ratchet4,
  riverifica CI/ambiente coerente Fase96. Non PASS nuovo.
- Skill registry precision: query memoria restituisce skill poco
  pertinenti/trusted false; trigger metadata Fase93, non bloccante push.

## Gap residui Fasi91-96 (non forzati)

91 provider free Inferway/Malibu/freelm: registrazione no-carta operator,
quota/termini/EU, eval PUBLIC shadow. 92 outcome reali/A-B cascade/
context, token miss/task -20% pari qualita. 93 skill trigger/cache
trust-policy-registry version/meta-router shadow/DB merge-purge-
ingestione-vector gate. 94 TUI budget soft, dashboard opt-in, profili
uso reale. 95 embed shadow, Kokoro/DiffCI/Serena/jscpd/markitdown
pin/hash/RAM/eval. 96 lock/SBOM/CI SHA pin, secret storici nomi-only,
mypy ambiente, soak/restore reali, maintenance T0+3/+7/+14.

## Preparazione push (non eseguito)

GO condizionato: commit vNext R0-R8 + consolidamento127 + doc128,
pinning esclusa, test sopra verdi, leak/secret scan da rieseguire
subito prima push, repo example-owner/fangbridge PRIVATE riverificato
2026-12-25 16:15 CET e da riverificare immediatamente prima push.
Comando dopo conferma operator:
  gh repo view example-owner/fangbridge --json visibility,isPrivate
  git push origin master
Rollback: revert doc128, poi blocchi R8..R0; Engram marker 689 resta
dato sintetico dichiarato, nessun DELETE senza operator.
NO-GO finche operator conferma esplicitamente dopo recap.
