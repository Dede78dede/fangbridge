# Fase 37 — Task Observer adattato + facciata log JSONL core

Data: 22 dicembre 2026, notte. Base: roadmap report 51 §2.2 e Fase 37,
Fase 33 commit `fcc3a2c`, Fase 32 `4aa369d`, Fase 34 `03297d0`,
Fase 35 `93a4ea5`, Fase 36 `8aef64e`. Repo `~/.deepseek` su local-host,
master, working tree pulito all'avvio (7 commit avanti su origin),
sessione operator non toccata (nessun profilo/config applicato, sequenza
singola, RAM disponibile ~1,2 GB con swap alta). **Nessun push**
(push solo a fine Fase 45, repo privato da riverificare).

## 1. Analisi preliminare (evidenza, prima di toccare codice)

- Logging core frammentato: `src/fangbridge/utils/logging.py` (97 LOC,
  JSON su file per-server, importato da memory/scheduler/webui/
  config_loader), `log_enhanced.py` mai importato fuori da se stesso
  (e il suo esempio loggava il prompt come `path`: lasciato fuori
  perimetro, candidato scarto), audit negazione L1/L3 gia' JSONL
  (`hooks/audit_log.py`, schema proprio livello/canale/tool/...),
  telemetria `turn_end`/`subagent_tracker` su `turn_usage.jsonl` con
  schema proprio, permessi file log 664/644.
- **Bug dimostrato** in `utils/logging.py`: filtro livelli invertito
  (`if LEVELS[level] > _current_level: return`), con default INFO
  scartava WARNING ed ERROR — i log core perdevano proprio gli errori.
- Nessun Task Observer esistente; skill CodeWhale scoperte da
  `skills_dir = ~/.deepseek/skills` (config reale letta, non toccata);
  `skills/` e' in `.gitignore` ma le skill FangBridge sono tracciate
  con add forzato (precedente `fangbridge-subagents`).
- Baseline prima delle modifiche: test Fase 35+36+logging
  **36 passed**. structlog e' in `pyproject` dependencies ma non usato
  dal core: resta fuori (decisione stdlib-only, report 51 §2.2).

## 2. Implementazione (reversibile, verifica per lotto)

### Lotto A — facciata `fang_log` stdlib-only

- `src/fangbridge/utils/fang_log.py` (~190 LOC, solo stdlib): record
  JSONL con campi fissi in ordine `ts, level, event, component,
  session` + extra sanitizzati; campi fissi non sovrascrivibili;
  `event/component/session` ridotti a slug (identificatori, mai testo
  libero). Destinazione stderr per default (mai stdout: protocollo MCP
  stdio; journald per le unit), file con `FANG_LOG_FILE`/`path`
  creato 0600 (directory 0700 se creata). Filtro `FANG_LOG_LEVEL`
  corretto, `force=True` per chi filtra a monte. Fail-open: non
  solleva mai. API: `build_record`, `emit`, `log_event`,
  `get_logger(component).info(event, **fields)`.
- Anti-segreti/prompt: chiavi sensibili (secret/token/password/
  api_key/auth/prompt/content/message/...) redatte ricorsivamente,
  valori ripuliti dai pattern noti (sk-, Bearer, ghp_/github_pat_,
  AKIA, xox, JWT, chiavi private, credenziali in URL, token
  credential-like con keyword incorporata) e troncati a 240 caratteri;
  eccezioni dichiarate per i conteggi (`input_tokens` ecc.).

### Lotto B — migrazione opportunistica core (mai big-bang)

- `utils/logging.py` riscritto come shim su `fang_log`: API e file
  storici preservati (`init_logger/set_level/set_uuid/debug/info/
  warn/error/log_stats`, `logs/<server>.json.log`, alias
  server/message), **filtro livelli corretto**, messaggio libero
  ridotto a slug-evento (un prompt passato per errore non viene
  scritto). Call-site migrati a `fang_log` diretto: scheduler
  (`hand_failed` con error_type), config_loader, webui. Resta su shim
  solo `core/memory.py` (`init_logger`, residuo dichiarato).
- Hook core migrati con schema legacy preservato: `audit_log.py`
  (chiavi livello/canale/tool/decisione/regola/sessione + campi
  fissi, rotazione 5 MB invariata, fallback scrittura storica se la
  facciata non e' importabile), `turn_end_hook` telemetria e
  `subagent_tracker_hook` (usage sanitizzato ricorsivamente) su
  `turn_usage.jsonl`. Config hook CodeWhale invariata: stessi comandi.
- Server MCP (192 file) non toccati: migrazione opportunistica futura
  server per server, come da roadmap.

### Lotto C — Task Observer adattato

- `scripts/fang-task-observer` (stdlib): `checkpoint` fine fase,
  `propose`, `decide`, `list`, `stats`. Log locale
  `~/.deepseek/logs/task-observer.jsonl` **0600**, fuori git
  (`logs/` gitignored), record via `fang_log`.
- Regole codificate, non solo documentate: **nessuna auto-modifica**
  (scrive solo il suo log; `decide` registra `applied: false`),
  proposte nascono `status=proposed`, decisione solo con
  `--by operator` esplicito e append-only, **`--actor subagent`
  respinto in scrittura** (subagenti solo report, registra
  l'orchestratore dopo verifica).
- Skill leggera `skills/fangbridge-task-observer/SKILL.md` (add
  forzato come le altre skill FangBridge): checkpoint a fine fase,
  metrica azionabili, rollback rimozione skill+CLI.
- Primo checkpoint reale registrato a fine fase (dopo il commit, col
  suo hash): osservazioni e proposte azionabili di questa fase.
  Il ratio >=30% con un solo checkpoint non e' significativo:
  gate da valutare con dati reali alla revisione Fase 48.

### Test e documenti

- `tests/test_fase37_task_observer_log.py` (15 test): campi fissi/
  slug/non-sovrascrivibili, **canarino** in chiavi sensibili, prompt,
  strutture annidate, valori con pattern segreto, messaggio legacy,
  testo proposta observer; file 0600, filtro livelli, fail-open;
  shim logging (WARNING non piu' scartato); audit schema legacy;
  telemetria turn_end senza prompt; observer checkpoint/proposte/
  subagent respinto/decide solo operator/stats.
- CI: test Fase 37 nel subset coverage; `fang_log` nel lotto mypy
  strict (override pyproject + comando CI). COESIONE,
  MATRICE-COERENZA, TEST_REGISTRY aggiornati; questo report in
  `docs/57-fase37-task-observer-log.md`.

## 3. Misure e verifica

- **Test Fase 37: 15 passed**. Subset CI completo (28 file, superset
  fast suite): **257 passed, 7 skipped** (233 Fase 35 + 9 Fase 36 +
  15 Fase 37). Test logging+Fase 35+Fase 37: 42 passed.
- **Canarino**: assente da tutti i record (unit test + smoke hook
  reali con HOME isolata: payload subagent/turn_end con prompt
  canarino, exit 0, `usage.prompt` redatto, grep canarino = 0).
  Bug trovato e corretto in smoke: pattern `sk-` matchava dentro
  "task-observer" (ora word-boundary + lunghezza minima); `%` in
  help argparse e canarino libero nel testo proposta corretti con
  test a copertura.
- **Mypy**: src 58 file 0 errori; strict lotto (audit/turn_end/
  subagent/fang_log) 0 errori. **Ruff** sui file nuovi/modificati:
  pulito (resta N806 preesistente in scheduler, non toccato).
- Nessun profilo/config CodeWhale modificato; nessun demone nuovo;
  RAM: nessun processo residente aggiunto (CLI on-demand).

## 4. Blocchi, residui, rollback

- Nessun blocco. Residui dichiarati: (a) `core/memory.py` ancora su
  shim `init_logger`; (b) `log_enhanced.py` inutilizzato e con
  esempio che logga prompt: candidato REGISTRO-SCARTI/revisione
  Fase 48, non rimosso in questa fase; (c) server MCP e
  `fangbridge_logging`/`fang_log_tail` non migrati (opportunistico);
  (d) permessi storici file log esistenti (664/644) non cambiati:
  i nuovi file nascono 0600, chmod retroattivo da decidere;
  (e) ratio azionabili observer da misurare su piu' fasi (Fase 48).
- Rollback: backup `~/backups-fangbridge/fase37-20261222/` (hook,
  logging, scheduler/config_loader/webui, pyproject, ci.yml);
  `git revert` del commit di fase rimuove facciata/observer/skill
  (hook tornano alla scrittura storica). Log observer cancellabile
  da operator senza effetti.
- Commit locale con scan segreti, nessun push (fine Fase 45).
