# Fase 35 — Coverage branch src+hooks + mypy strict core lotto 1

Data: 22 dicembre 2026, notte. Base: roadmap report 51 §2.3–2.4 e Fase 35,
Fase 33 commit `fcc3a2c`, Fase 32 `4aa369d`, Fase 34 `03297d0`. Repo
`~/.deepseek` su local-host, master, working tree pulito all'avvio, sessione
operator non toccata (nessun profilo applicato, sequenza singola, RAM
disponibile ~1,1–1,3 GB, test pesanti uno alla volta con timeout).
**Nessun push** (push solo a fine Fase 45, repo privato da riverificare).

## 1. Analisi preliminare (evidenza, prima di toccare codice)

### Toolchain reale
- Sistema: python3 3.14.4 senza pytest/mypy/coverage. Venv esistente
  `~/venvs/fangbridge` (3.14.4): pytest 9.2.0, mypy 2.5.0, ruff 0.17.8,
  hypothesis 6.177.1, **niente coverage**. User site-packages 3.13
  orfano dall'upgrade 3.13→3.14 (blocco noto Fase 33) contiene
  coverage 7.14.0: importato sotto 3.14 da copia isolata in
  `/tmp/fase35-covlib` (solo pacchetto coverage, niente shadowing di
  pytest; tracer C 3.13 non caricato, core sys.monitoring/puro).
  Zero pacchetti scaricati/in installati su local-host.
- CI (`.github/workflows/ci.yml`): python 3.13, fast suite 6 file,
  mypy src **non bloccante** (`continue-on-error`), nessuna coverage.
  `requirements-dev.txt` pinnato senza coverage.

### Mypy: lo "strict" dichiarato non era quello misurato
- `pyproject.toml` dichiarava `[tool.mypy] strict=true` con
  `warn_return_any=false`, `warn_unused_ignores=false`.
- Con la cache esistente: `mypy src/fangbridge` = **0 errori / 57 file**.
- Con `--strict` esplicito (bundle pieno mypy 2.5.0): **26 errori in
  15 file** (15 `no-any-return`, 11 `unused-ignore`); 42/57 file src
  già puliti sotto strict pieno, inclusi core db/memory/memory_tiers/
  session, resilience/defense, config, sudo_manager.
- Hooks fuori scope CI: `--strict` su `hooks/` = **88 errori / 8 file**
  (message_submit 33, gate, health, turn_end, test_hooks 12, minori).
- Trappola verificata in implementazione: `strict=true` dentro un
  `[[tool.mypy.overrides]]` **trapela a tutti i moduli** in mypy 2.5.0
  (src fuori lotto passava a 26 errori anche con cache fresca);
  `warn_redundant_casts` non è flag per-module. Override quindi con
  bundle elencato flag per flag (13 flag estratti dal sorgente mypy
  2.5.0 installato).

### Coverage: denominatore e subset
- Suite completa (247 file, ~2.239 test Fase 29) troppo pesante su
  local-host con sessione attiva: subset rappresentativo dichiarato, come
  da task. Denominatore onesto con `source=["src/fangbridge","hooks"]`
  (omit solo `hooks/test_hooks.py`, script di test): **4.864 statement,
  1.210 branch, 64 file** (57 src + 7 hooks).
- `--source=src,hooks` raccoglieva zero dati; serve `src/fangbridge`.
- Gli hook girano normalmente come subprocess (non tracciati): senza
  test in-process la loro copertura sarebbe ~0 nonostante gate/eval.
- Subset scelto: fast suite CI (6) + Fase 32/33/34/35 + memory_tiers/
  router/config/memory + 13 file core economici verificati uno a uno
  (defense/config_loader/tiers_85/router_85/session/gateway/memory_85/
  gateway_85/config_85/memory_sync/defense_final/router_final/
  gateway_final) = **27 file**.

## 2. Implementazione

### Mypy strict lotto 1 (override, non globale)
- Annotazioni sicure (nessun cambio semantico, un solo coercion
  `str(v.get("command") or "")` in health worker, stesso percorso
  spawn_error) in 6 hook: `audit_log`, `tool_call_before_gate`
  (fallback audit con firma identica), `on_error_hook`,
  `subagent_tracker_hook`, `turn_end_hook`, `health_refresh_hook`.
  Backup pre-modifica: `~/backups-fangbridge/fase35-20261221/`.
- `pyproject.toml`: globale reso esplicito = bundle strict 2.5.0 meno
  `warn_return_any`/`warn_unused_ignores` (pin del bundle, cambia tra
  versioni); `[[tool.mypy.overrides]]` strict pieno flag-per-flag su
  13 moduli: 6 hook sopra + `fangbridge.core.db`, `.core.memory`,
  `.core.memory_tiers`, `.core.session`, `.resilience.defense`,
  `.config`, `.sudo_manager`.
- Prova che l'override morde solo il lotto: modulo sonda `audit_log`
  con return-Any → errore `no-any-return`; stesso codice come modulo
  fuori lotto → pulito.
- CI: mypy src **bloccante** (0 errori cache fresca verificato) +
  step mypy lotto 1 bloccante. Niente strict globale (roadmap §2.3).

### Coverage branch + gate CI
- `pyproject.toml [tool.coverage.run]`: `branch=true`,
  `source=["src/fangbridge","hooks"]`, omit test_hooks;
  `[tool.coverage.report] fail_under=19.5`.
- `requirements-dev.txt`: `coverage==7.14.0` pinnata (versione
  verificata su local-host; in CI viene installata, su local-host non installata).
- CI: step coverage sul subset 27 file (superset della fast suite,
  che viene assorbita) + `coverage report` con fail_under da config.
- `tests/test_fase35_coverage_mypy.py` (19 test): hook lotto 1
  importati e chiamati in-process con log/DB su tmp (gate deny/ask/
  allow/MCP/fail-open, audit JSONL+rotazione, health probe
  spawn_error/protocollo, turn_end classify/telemetry/consolidate,
  on_error/subagent fail-open) + asserzioni config coverage/mypy/CI.

## 3. Misure e verifica (local-host, sequenza singola)

- **Coverage subset 27 file**: **233 passed, 7 skipped in 37,1 s**
  sotto coverage (wall 39,8 s, RSS max ~115 MB). Totale combinato
  **21,78%** (statement 23,07%: 1.122/4.864; branch 16,61%:
  201/1.210, 55 parziali). Split: src 18,70% (57 file), hooks 42,69%
  (7 file; gate 83,6%, audit 88,2%, on_error 79,3%, subagent 77,8%,
  turn_end 65,8%, health 49,1%, message_submit **0%**).
  `fail_under = 21,78 − 2 = 19,5`. Gate provato: report rc=0 a 19,5;
  `--fail-under=99` → exit 2. **Non confrontabile** con l'81% di
  maggio (suite completa, denominatore diverso): è anti-regressione
  del subset, non un feticcio (roadmap §2.4).
- **Mypy prima/dopo**: hooks strict 88 → **45 errori** (solo
  `message_submit_hook` 33 + `test_hooks` 12, fuori lotto); lotto 1
  13 file strict pieno via override: **0 errori**; src config
  corrente cache fresca: **0/57**; src strict pieno resta 26/15 file
  fuori lotto (prossimi lotti: cast sicuri + unused-ignore da
  valutare per piattaforma, non rimossi alla cieca).
- Test Fase 35: 19 passed. Eval offline Fase 34: 35/35 (gate
  invariato). Ruff sui file nuovi/modificati: pulito eccetto 9 rilievi
  preesistenti nel gate (E501/C901/UP031, già noti Fase 34).
  `py_compile` hook: ok. Fast suite assorbita nel subset (233 passed
  la include).
- Interruzioni SSH transitorie ripetute durante la fase (proxy/tunnel,
  come Fase 34; una anche lato VM Muse): nessun processo residuo su
  local-host, run pesanti rieseguiti da script su local-host con log, risultati
  verdi. Sessione operator e profili MCP non toccati.

## 4. Blocchi, residui, rollback

- **Blocco registrato — toolchain dev 3.14**: coverage assente dal
  venv fangbridge e dal python di sistema; misura fatta con coverage
  7.14.0 esistente nel site-packages 3.13 orfano, copia isolata /tmp.
  In CI coverage si installa da requirements-dev. Su local-host resta da
  reinstallare la toolchain dev per 3.14 (residuo Fase 33, fuori fase:
  nessun download in questa fase).
- Residui dichiarati: (a) `message_submit_hook` 33 errori strict e
  0% coverage: candidato lotto 2 con test in-process dedicati;
  (b) src strict pieno 26 errori/15 file fuori lotto; (c) coverage
  subprocess (MCP server, hook via subprocess) non tracciata:
  servirebbe `COVERAGE_PROCESS_START`+pth, non attivato; (d) subset
  27 file ≠ suite completa: numero reale del subset, dichiarato.
- Rollback: revert del commit Fase 35 (config/CI/annotazioni/test);
  backup file pre-modifica in `~/backups-fangbridge/fase35-20261221/`;
  nessun dato persistente, nessun demone, nessun profilo toccato.
  Abbassare `fail_under` richiede decisione registrata.
- Commit locale con scan segreti, nessun push (fine Fase 45).
