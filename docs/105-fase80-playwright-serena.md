# 105 — Fase80 Playwright public isolato / Serena potata blocked

Data: 2026-12-24. Uso personale semplice, fuori
core/default/daemon/CodeWhale, nessun push, pinning esclusa.
Pin in `config/p1-pins.json`; stato in
`config/p1-gate-registry.json` + `config/component-state.json`
(`playwright-public` opt_in, `serena-readonly` **blocked**).
Dettaglio eval: `evals/fase80-playwright-serena.json`.

## Pin, integrita', licenze (audit 2026-12-24)

| Tool | Versione | Integrity | Licenza | Install isolato |
|---|---|---|---|---|
| `@playwright/cli` | 0.1.27 | sha512 `DME+yOl1kdojXje+0sOSUUNaH+/tcRD2mfOCpvS1S0vgRf+UMuq4u8phMCUUNLcfEk/S1e+Ho47S8y4OUgFm5Q==` | Apache-2.0, Node >=20 | prefix `~/.local/share/fangbridge/p1/playwright-cli-0.1.27` (20 MB), `--ignore-scripts --save-exact` |
| `serena-agent` | 2.1.0 | wheel sha256 `cc6ae542c39b4de5d98cdf35a4ceb0b551f316c5f22e9d0f0b0c5f35d6b95d87` | GPL-3.0-or-later, Python >=3.11,<3.15 | venv `~/.local/share/fangbridge/p1/serena-2.1.0/venv` (139 MB) da wheelhouse locale |
| `pyright` (LSP) | 1.1.403 | wheel sha256 `c0eeca5aa76cbef3fcc271259bbd785753c7ad7bcac99a9162b4c4c7daed23b3` | MIT | venv separata (47 MB), `ls_path`, niente uv/uvx |

- Playwright transitivo pinnato nel lock del prefix:
  `playwright`/`playwright-core` 1.67.0-alpha-2026-12-17
  (integrity in p1-pins). `npm audit` 0 vulnerabilita',
  signatures 3/3, attestations 3. MCP `@playwright/mcp` 0.0.88
  non installato: CLI preferita, nessuno schema MCP residente.
- Browser: Chrome di sistema 159.0.8154.112 headless con
  sandbox attiva (`--no-sandbox` assente in eval), nessun
  download browser/headless-shell. Se Chrome manca, wrapper
  `blocked_no_system_chrome` (exit 3), mai auto-download.
- Serena: wheelhouse 73 file/24 MB con hash registrati
  (`wheelhouse.sha256` nel prefix); PyYAML 6.0.2 e proxy_tools
  sono sdist su Python 3.14, build con build-wheelhouse pinnata
  (setuptools 84.2.1, wheel 0.48.0, Cython 3.3.2, hash
  registrati). GPL: solo processo esterno isolato, nessun
  codice Serena nel repo, nessuna importazione/linking.

## Playwright: opt-in public isolato

Wrapper `scripts/fang-playwright-public` (modulo
`src/fangbridge/playwright_serena.py`), una sessione/una tab:

```bash
scripts/fang-playwright-public open https://example.com
scripts/fang-playwright-public snapshot
scripts/fang-playwright-public click <ref>
scripts/fang-playwright-public fill <ref> <testo>
scripts/fang-playwright-public goto <url-in-allowlist>
scripts/fang-playwright-public screenshot   # output auto+retention
scripts/fang-playwright-public close
# locale sintetico: open http://127.0.0.1:PORTA --allow-local
```

- Azioni ammesse: open/goto/snapshot/find/click/fill/type/
  select/check/uncheck/hover/press/screenshot/console/tab-list/
  reload/go-back/go-forward/close/status. Rifiutate dal wrapper:
  eval, run-code, upload, drop, cookie-*, local/session-storage,
  state-load/save, webmcp-*, tab-new/close/select, attach/detach
  (mai profilo loggato), route/request*, tracing/video/recording,
  install/install-browser, pdf, opzioni libere `--*`.
- Config generata: `isolated` (profilo in memoria), headless,
  `chromiumSandbox`, service worker bloccati, download rifiutati,
  `webmcp: false`, `allowUnrestrictedFileAccess: false`,
  idle-timeout 300 s, timeout azione 5 s/navigazione 20 s,
  wrapper timeout duro con kill del gruppo (default 60 s).
- Origini: URL solo https public (niente credenziali, IP
  privati/metadata, host locali); http solo loopback con
  `--allow-local`. Allowlist = origine iniziale +
  `--allow-origin` esplicite, passata a `allowedOrigins` e
  ricontrollata dal wrapper su tab/URL dopo ogni azione
  mutante: fuori allowlist = sessione chiusa. Nota onesta:
  `allowedOrigins` Playwright e' guardrail, non boundary
  (redirect non coperti upstream); il ricontrollo wrapper ha
  chiuso la sessione sul redirect iana.org -> www.iana.org non
  dichiarato in eval. DNS rebinding non risolto: solo pagine
  PUBLIC, nessun login, nessun dato internal/secret.
- Output snapshot/screenshot in
  `~/.local/state/fangbridge/playwright-public/output`,
  retention 7 giorni + cap 50 MB (prune a open/close/status),
  HOME/XDG isolati, env ripulita dai segreti. Profilo opt-in
  persistente: non core, non implementato in Fase80.

Eval 5 task su local-host (dettaglio JSON): (1) example.com
open/snapshot/find ok, open 6,58 s; (2) click verso origine
allowlist esplicita (www.iana.org) e ritorno ok, 5,35 s;
(3) form locale sintetico fill+click, testo risultato ok;
(4) goto fuori allowlist rifiutato, click cross-origin
bloccato da allowedOrigins (chrome-error, nessun contenuto
altra origine); (5) screenshot ok, unsafe 7/7 rifiutate,
close senza sessione/profilo residuo. PSS picco albero
daemon+Chrome 419 MB (gate <=700), RSS somma naive 1.171 MB
(shared contate piu' volte, non usato come gate), 14 processi.
Gate PASS: opt_in.

## Serena: potata ma BLOCKED gate RAM

Wrapper `scripts/fang-serena-readonly --project <path>` (MCP
stdio), **disabilitato di default**: senza
`FANG_SERENA_ENABLE=1` esplicito di operator risponde
`blocked_not_enabled` exit 3.

- Default upstream pericolosi corretti: `agent_interface:
  tools` (mai REPL; upstream default REPL), dashboard/GUI/
  open-on-launch off, `SERENA_USAGE_REPORTING=false`, modi
  planning+no-memories, base/default modes vuoti (upstream
  interactive+editing), progetto `read_only: true`,
  `activation_command` vuoto, trusted solo il progetto scelto
  (serve a `ls_path` pyright pinnato; niente uv/uvx/download
  LSP a runtime), LSP Python soltanto, stato/config/log fuori
  progetto, env ripulita, PATH ristretto.
- `fixed_tools` = 8 read-only: list_dir, find_file,
  get_symbols_overview, find_symbol, find_referencing_symbols,
  find_declaration, search_for_pattern,
  get_diagnostics_for_file. Proxy MCP: filtra tools/list,
  rifiuta calls fuori allowlist (shell/edit/memoria/onboarding/
  activate_project/REPL), timeout duro con kill gruppo,
  instructions ridotte a nota breve.
- Schema: originale 8 tool 15.269 char (~3.817 token stimati,
  sopra gate 1.500); proxy la pota (descrizioni brevi, schema
  senza title/description per-parametro, tipi invariati) a
  4.324 char (~1.081 token stimati): gate schema PASS solo
  con potatura proxy.
- Eval sintetica Python (4 file, Engine/helper/referenze/
  diagnostica): init 4,67 s, 8/8 call ok (overview, find,
  referencing 2,1 s, declaration, search, diagnostics
  Pyright `reportUndefinedVariable`), refused 5/5, dashboard
  24282-24286 non in ascolto, progetto invariato hash
  (zero write, nessun `.serena` nel progetto).
- **Gate RAM FAIL**: PSS picco 278,4 MB (272,3 con cap heap
  Node 96 MB) > 250 MB su progetto sintetico minuscolo; su
  repo reale sarebbe peggio. Confronto codebase-memory stesso
  sintetico: init 0,02 s, PSS ~10,5 MB, index 0,1 s, search
  0,01 s corretta; schema 11.993 char (~2.998 token, gia' in
  core-lite). Serena aggiunge diagnostica/referenze LSP
  precise ma non batte codebase-memory su RAM/startup:
  verdetto osserva/blocked, non adottata, wrapper disabilitato.
  Riattivazione solo con decisione operator accettando RAM, o
  LSP piu' leggero verificato con nuovo gate.

## Uso e gate aperti

```bash
scripts/fang-playwright-public open https://example.com
scripts/fang-playwright-public snapshot
scripts/fang-playwright-public close
# Serena: bloccata; solo decisione operator
FANG_SERENA_ENABLE=1 scripts/fang-serena-readonly --project /path
scripts/fang-p1-audit && scripts/fang-cohesion-check
```

Aperti (operator): push privato; profilo Playwright persistente
solo se serve davvero (fuori core, decisione separata);
Serena enable/RAM o LSP leggero con re-gate; aggiornamenti
versione solo con re-audit pin+integrity+licenza. Rollback:
rimuovere prefix p1 `playwright-cli-0.1.27` e
`serena-2.1.0`, stato `~/.local/state/fangbridge/
{playwright-public,serena-readonly}`, revert commit Fase80.
