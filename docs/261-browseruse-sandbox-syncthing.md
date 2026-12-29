# Fase261 — BrowserUse sandbox wiring + Syncthing opener

Data: 2026-12-29. Autorizzazione operator: chiusura blocco
B-D/WebUI/BrowserUse/Syncthing. `browseruse_sandbox.py` era presente
untracked; questa fase lo verifica, lo collega al runner shadow
esistente e lo committa con il residuo Syncthing. Nessun residente/
default/live nuovo: `browser-use-shadow` resta **shadow**, core-lite
invariato, catalogo/componenti invariati (128/109).

## BrowserUse sandbox (shadow)

- `src/fangbridge/browseruse_sandbox.py`: il codice Python scritto
  dal modello e trattato come ostile. bubblewrap (namespace
  user/mount/net/pid/ipc/uts/cgroup, `--clearenv`, cap drop ALL, FS
  selettivo read-only `/usr`, `/etc/ssl`, `/etc/fonts`, Chrome, venv
  BrowserUse; home/repo/segreti assenti; job effimero 0700 bind su
  `/job`; rete solo loopback, nessun DNS). systemd-run --user
  --scope solo limiti risorse (MemoryMax/High, CPUQuota, TasksMax,
  prlimit nofile/core/fsize): mai fallback fuori sandbox.
- Egress proxy fuori dalla sandbox su unix socket nel job dir;
  dentro, forwarder loopback 127.0.0.1:18080 per Chrome
  (`--proxy-server`, QUIC off, profilo effimero) e client LLM.
  Proxy: solo `CONNECT host:443` verso allowlist domini esplicita
  (match esatto/sottodominio), DNS risolto host-side, rifiuto se
  **qualsiasi** risposta non e IP globale (anti-rebinding/SSRF),
  connessione all'IP validato (pinning, niente TOCTOU); HTTP in
  chiaro, altre porte, host locali: rifiutati. Cap connect/
  concorrenza/byte, eventi audit solo kind/host/decisione/motivo.
- Chiave LLM mai dentro: dentro solo dummy token per-job; il proxy
  inietta la chiave vera host-side verso upstream https configurato,
  solo `POST /v1/chat/completions`, modello in allowlist, cap
  richieste/byte richiesta-risposta. Nessun upstream = LLM rifiutato.
- Preflight fail-closed a ogni run (bwrap, systemd user bus + scope
  probe, venv, Chrome): check fallito = blocked, mai esecuzione
  fuori sandbox. Orfani: stop unit scope sempre + verifica non
  attiva; job dir rimossa a fine run.
- Wiring runner esistente `scripts/fang-browser-use-shadow`:
  `status` include stato sandbox (lettura, non esegue nulla),
  `run --allow-domain <dominio>` delega a `run_browseruse_agent`
  con **nessun LLM configurato** => sempre `blocked` con pezzi gate
  mancanti elencati (allowlist/LLM/modello), exit 3, nulla eseguito;
  `smoke <url> --allow-domain <dominio>` e lo smoke PUBLIC senza
  LLM/chiavi in sandbox (proxy https + Chrome + Browser locale),
  senza allowlist blocked senza eseguire. Configurare upstream/
  modello/cap e decisione operator separata. Mai cloud browser,
  login, cookie operator, CAPTCHA solver, proxy a pagamento.

## Evidenza negativi reali su local-host (2026-12-29)

Eseguiti in sandbox vera (bwrap+systemd scope), nessun LLM/chiave,
nessuna connessione esterna (solo rifiuti):

- Dentro: `/home` vuoto, home utente/repo/secrets assenti, env con
  soli nomi segreto dummy (`dummy-*`), egress diretto 1.1.1.1:443
  `OSError`, DNS `gaierror`, job dir 0700, orfani assenti.
- Proxy dall'interno: CONNECT dominio fuori allowlist 403,
  CONNECT allowlist porta 80 403, HTTP absolute-form 403, POST LLM
  senza upstream 403, CONNECT localhost 403; eventi audit
  `rejected` con motivo, nessun header/chiave/task.
- Runner: `fang-browser-use-shadow run ... --allow-domain
  example.com` => `blocked` gate `llm_upstream`, exit 3.

Limite dichiarato: smoke agente completo con LLM e fetch https
allowlist reale **non** eseguiti (gate operator senza upstream/
modello/cap); evidenza su quel percorso e mock (transport/resolver/
connector) nei test, non live.

## Syncthing

- `fangbridge_android.py`: REST loopback con opener **senza proxy
  env e senza redirect** (un `HTTP_PROXY` estraneo non deve
  instradare la richiesta con header API-key verso un egress proxy;
  un 3xx locale non deve portare la chiave fuori box), path fissi
  in allowlist (`/rest/system/status`, `/rest/config/folders`).
- **Raw output rimosso**: fallback CLI non restituisce piu `raw`/
  `folders_raw` al modello (solo status/`cli_ok`/fallback dichiarato,
  folders vuota dichiarata), e la lista REST non restituisce piu i
  path locali delle cartelle (solo id, conteggio device, paused).
  Chiave sempre processo-only, mai loggata/restituita (Fase254).

## Conteggi

Catalogo/componenti 128/109 invariati (stesso id
`browser-use-shadow` shadow, detail/doc/gate aggiornati a Fase261).
Test manifest/in CI 386/165 -> 387/166. Fix collaterale dichiarato:
race PSS in `run_bounded` (campionamento root-first/diretto, il
picco di processi corti leggeva 0 sotto carico).

Test in `tests/test_fase261_browseruse_syncthing.py` (gate+coverage
CI): domini/allowlist, resolve-global anti-rebinding mock, env
dummy-only e destinazioni bind, egress proxy su unix socket tmp
(negativi 403, CONNECT allowlist con relay mock e IP pinnato, LLM
gate dummy/modello/cap con chiave iniettata solo host-side e mai in
risposta/eventi), agente blocked senza allowlist/LLM/modello senza
esecuzione, wiring runner blocked/status, Syncthing fallback senza
raw (canary non restituita), opener no-proxy/no-redirect, path
cartelle rimossi, chiave mai restituita.
