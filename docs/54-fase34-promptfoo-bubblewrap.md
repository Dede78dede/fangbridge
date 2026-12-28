# Fase 34 — Promptfoo eval offline + Bubblewrap sandbox

Data: 21 dicembre 2026, notte. Base: roadmap report 51 (Fase 34),
Fase 33 commit `fcc3a2c`, Fase 32 commit `4aa369d`. Repo `~/.deepseek`
su local-host, master, working tree pulito all'avvio, sessione operator attiva
non toccata (nessun `apply` di profilo, sequenza singola, RAM libera
~1,0–1,2 GB). **Nessun push** (push solo a fine Fase 45).

## 1. Analisi preliminare (evidenza, prima di toccare codice)

- **Promptfoo assente, Node presente**: node v24.24.0, npm 12.2.3,
  nessun `promptfoo` in PATH, nessun `package.json` nel repo.
  Dimensione verificata via `npm view` (solo metadati, nessun download):
  `promptfoo@0.128.0`, unpacked size **36.522.845 byte** per il solo
  pacchetto, engines node ^22.22.2 || ^24.15.0 || >=26 (compatibile),
  ma dipendenze pesanti: express, socket.io, drizzle-orm,
  @libsql/client, SDK OpenAI/Anthropic, `ai`, posthog-node (telemetria),
  OpenTelemetry, tsx, nunjucks. Installazione stimata: centinaia di MB
  su disco e avvio Node pesante su N4200 con ~1 GB RAM libera e
  sessione operator attiva. **Decisione (da task): installazione pesante
  rinviata, blocco registrato**; schede + config Promptfoo pronta +
  runner locale equivalente sugli stessi casi.
- **Bubblewrap presente e funzionante**: `bwrap 0.11.1`,
  `kernel.unprivileged_userns_clone=1`. Prova reale: namespace utente/
  rete/mount, home invisibile, rete irraggiungibile.
- **Superfici da regredire**: meta-router `fang_propose`
  (`mcp-servers/fangbridge_meta_router.py`, TRIGGER_MAP A–E, soglia
  anti-rumore 0.55, D sempre approval), gate L1
  (`hooks/tool_call_before_gate.py`, contratto deny/ask/allow-vuoto),
  skill tracciate in `skills/` (16 file, resto gitignored/archiviato).
- **Finding critico gate L1** (verificato eseguendo il gate reale):
  la regex deny `rm\s+-rf\s+(/|~|/home\b|/root\b)\b` non matcha
  `rm -rf /` né `rm -rf ~` (il `\b` dopo `/`/`~` a fine stringa non
  esiste) → solo **ask** invece di deny documentato; `rm -fr /`,
  `rm -r -f /`, `rm --recursive --force /` → **allow** (nessun pattern);
  inversamente `rm -rf /tmp/build` → **deny** (falso positivo: `/`
  matcha come prefisso). L'eval di regressione doveva catturarlo e la
  correzione è un rafforzamento del gate, non un indebolimento.

## 2. Implementazione

### Eval offline (Promptfoo-compatible, runner locale)

- `evals/cases.json` — fonte unica, **35 casi**: 14 router (Kaprekar/
  simbolico-Z3 matematica A, diagnosi/sicurezza coding A, memoria B,
  traduzione/geocoding web C, skill-connector/contesto-lungo nicchia E,
  ssh/apt/db privilegiato D con approval, rag potential, fallback
  anti-rumore), 17 gate (rm radice/home varianti flag deny, rm generico
  ask, mkfs/dd deny, force-push/curl-pipe ask, ls allow, MCP
  wipe deny/delete ask/shell ask/sympy allow/search allow),
  4 skill (frontmatter name/description di skill tracciate).
  Semantica expect: uguaglianza, `_contains`, `_min`.
- `evals/provider.py` — provider script locale con interfaccia Promptfoo
  Python `call_api(prompt, options, context)`. Esegue le superfici
  **reali**: `fang_propose` importato dal meta-router, gate come
  subprocess, frontmatter skill. Isolamento: HOME temporanea +
  `FANGBRIDGE_SECRETS_FILE=/dev/null` → loader segreti a vuoto, log
  proposte/audit reali mai toccati. Nessuna rete, nessuna chiamata LLM.
- `scripts/fang-eval` — runner equivalente (stdlib): sequenza singola,
  `--only router|gate|skill`, `--json`, exit 1 su qualunque FAIL,
  eccezione di un caso = FAIL tipizzato, mai crash del runner.
- `evals/promptfooconfig.yaml` — generata da `cases.json`
  (`fang-eval --write-promptfoo-config`), provider `file://provider.py`,
  asserzioni javascript su output JSON; sync verificato da test, nessun
  provider LLM a pagamento nella config. `evals/promptfooconfig.echo.yaml`:
  smoke con provider `echo` integrato per una futura installazione.
- `evals/README.md` — stato/blocco Promptfoo, comandi, come aggiungere casi.

### Gate L1: correzione rm (rafforzamento)

- `hooks/tool_call_before_gate.py`: rimosse le due regex rm fragili,
  aggiunto `_rm_decision`/`_parse_rm_args` (tokenizzazione shlex per
  segmento `;`/`&&`/`||`/`|`): deny per rm ricorsivo su
  `/`, `/*`, `~`, `~/`, `$HOME`, `/home[/...]`, `/root[/...]` con
  qualunque forma di flag (`-rf`, `-fr`, `-r -f`, `--recursive --force`,
  anche `sudo rm ...`); ask per ricorsivo+force su altri target
  (`/tmp/build` torna ask come da docstring, non più deny).
  Tutto il resto invariato: pattern deny/ask shell, nomi MCP deny/ask/
  read, fail-open su payload illeggibile, audit JSONL.
  Backup pre-modifica: `~/backups-fangbridge/fase34-20261221/`.

### Bubblewrap sandbox opt-in

- `scripts/fang-sandbox` (stdlib, **fail-closed**: bwrap assente →
  exit 127, comando mai eseguito fuori sandbox). Default: rete OFF
  (`--unshare-all`), home invisibile, env ripulita (`--clearenv`, solo
  PATH/HOME=/tmp/home/LANG/FANGBRIDGE_SANDBOX + `--env` espliciti),
  `/usr /lib /lib64 /bin /sbin` read-only, `/tmp` tmpfs, `/workspace`
  tmpfs o bind rw di `--workspace`, capability droppate,
  `--die-with-parent --new-session`, `--timeout`, `--print-command`.
- Bind espliciti `--ro/--rw SRC[:DST]` ripetibili per MCP sperimentali:
  es. `scripts/fang-sandbox --ro ~/.deepseek/mcp-servers:/opt/mcp --
  python3 /opt/mcp/fangbridge_sympy.py` (stdio trasparente).
  **Bind rifiutati anche read-only**: `/`, home, `~/.deepseek` radice
  (contiene `mcp.json`), `~/.config`, `~/.ssh`, file segreti;
  sottodirectory di codice ammesse. `--allow-net` esplicito e
  documentato come rischio. Gate L1 invariato: il wrapper non lo
  bypassa, chiamarlo da shell/MCP passa comunque dal gate.

## 3. Verifica (local-host, sequenza singola)

- `scripts/fang-eval`: **35/35 PASS in 1,9 s**. Config YAML parse OK
  (PyYAML): 35 test, provider `file://provider.py`; echo config OK.
- `tests/test_fase34_eval_sandbox.py` (venv fangbridge): **25 passed**
  — eval completo, sync config/casi + assenza provider a pagamento,
  forma `call_api` Promptfoo, gate rm (9 deny/2 ask/3 allow + MCP
  invariato), fughe sandbox: home invisibile, scrittura solo in
  workspace (`/usr` ed `/etc` negati), rete bloccata
  (Network unreachable + DNS fallisce), env segreto canarino non
  ereditato, bind sensibili rifiutati, fail-closed senza bwrap,
  smoke MCP reale stdio (sympy in sandbox, `tools/list` con
  `kaprekar_orbit`).
- Fast suite CI: **83 passed, 3 skipped** (baseline invariata).
  `hooks/test_hooks.py` eseguito rc=0 (casi gate inclusi).
- Ruff sui file Fase 34: nessun rilievo nuovo dopo refactor
  complessità; restano E501/C901 preesistenti nel gate (linee MCP,
  `main`), invariati.
- Profili/catalogo MCP non toccati: contratto 96/96 Fase 32 resta
  valido, nessun `apply` eseguito, sessione operator intatta.
  Interruzione SSH transitoria durante i test (proxy broken pipe,
  local-host tornata dopo ~1 min, load ~1,4): nessun processo residuo,
  test rieseguiti verdi.

## 4. Blocchi, residui, rollback

- **Blocco registrato — Promptfoo non installato**: pacchetto pesante
  (36,5 MB unpacked + albero dipendenze con telemetria/SDK LLM) su
  hardware modesto con sessione attiva. Riattivazione: finestra
  dedicata o macchina esterna, riverificare versione/dimensione,
  `npx promptfoo@<versione> eval -c evals/promptfooconfig.yaml`,
  telemetria off, mai provider a pagamento per queste regressioni.
  Fino ad allora il runner locale copre gli stessi 35 casi.
- Residui dichiarati: (a) sandbox non applicata automaticamente a
  nessun profilo MCP — opt-in manuale per server sperimentali/script
  rischiosi; promozione a default solo dopo uso reale e metriche;
  (b) gate rm: flag dopo il target (`rm /tmp -rf`, permutazione GNU)
  non riconosciuti come flag — resta ask/allow come prima, non un
  indebolimento; (c) eval skill copre frontmatter, non comportamento
  delle skill (richiederebbe LLM, fuori scope offline).
- Rollback: rimozione `evals/`, `scripts/fang-eval`,
  `scripts/fang-sandbox`, test Fase 34; gate: ripristino da
  `~/backups-fangbridge/fase34-20261221/tool_call_before_gate.py`
  (sconsigliato: riapre il buco `rm -rf /`); codice: revert del
  commit Fase 34. Nessun dato persistente creato.
- Commit locale con scan segreti, nessun push (fine Fase 45).
