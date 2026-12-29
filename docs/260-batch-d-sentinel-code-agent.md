# Fase260 — Batch D sentinel/code_agent hardening

Data: 2026-12-29. Autorizzazione operator: chiusura blocco
B-D/WebUI/BrowserUse/Syncthing. Le modifiche Batch D erano gia
presenti non committate (saltate in Fase255 WebUI); questa fase le
verifica, le completa e le committa separate. Prompt/Kaggle/Gocker/
nativi (Fasi256-259, gia committati) sono blocco successivo e non
sono toccati. Nessun modulo diventa live/default; core-lite
invariato; catalogo/componenti invariati (128/109).

## Hardening

- `fangbridge_sentinel.py`: zero shell, argv fissi ovunque, nessuna
  escalation e nessuna credenziale incorporata. Azioni distruttive
  (autoheal cleanup/kill, rollback settings, restart rete,
  auto-restore) **inerti di default**: eseguono solo con
  `operator_ok: true` esplicito **e** `plan` non vuoto, sottoinsieme
  allowlist senza duplicati e senza chiavi extra; qualsiasi altra
  forma fallisce chiusa senza eseguire nulla. Autoheal esegue solo
  azioni pianificate **e** attualmente triggerate dalle soglie di
  scan; docker prune e restart Ollama ritirati (dichiarati, mai
  eseguiti). Kill solo PID propri `fangbridge_*` >1h ri-validati da
  `/proc` al momento del kill. Rollback solo da directory backup
  allowlist (figlia diretta, nome `settings_<timestamp>`, niente
  symlink, contenuti sottoinsieme allowlist + `index.json`,
  destinazioni fisse non symlink), con backup pre-rollback
  0700/0600. Diagnostica read-only deterministica: nessun contenuto
  log/report verso LLM/provider; probe Ollama loopback con opener
  **senza proxy env e senza redirect**. Tipi completi, rimosso
  `mypy: ignore-errors`.
- `fangbridge_code_agent.py`: `code_self_repair` **ritirato** —
  assente da tools/list, chiamata diretta fail-closed inerte per
  qualsiasi argomento; nessuna shell arbitraria, nessun comando test
  del chiamante, nessuna scrittura file nel modulo. Tool sicuri
  preservati (gate review deterministico, indice semantico AST,
  riferimenti, hotspot, chunking, guard anti-pattern, gate decision,
  multi-review). Letture solo file regolari sotto radici allowlist
  (repo, `~/Progetti`), estensioni allowlist, cap dimensione, rifiuto
  nomi sensibili in **qualsiasi** componente del path
  (env/secret/credential/token/key, `.ssh`/`.gnupg`); traversal,
  escape via symlink e path assoluti fuori radici rifiutati prima di
  ogni lettura. Review AI esplicita: deterministica di default, code
  al gateway locale solo con `include_ai: true` booleano;
  subprocess gateway a argv fisso (interprete + path nel repo),
  nessuna stringa del chiamante in argv. Nessuna credenziale letta
  dal modulo (il figlio gateway possiede le chiavi provider). Tipi
  completi, rimosso `mypy: ignore-errors`.

## Governance

- `fangbridge_sentinel` resta `system` per nome; `fangbridge_code_agent`
  resta `system` per stem esatto in `scripts/fang-mcp-risk-map`
  (`SYSTEM_STEMS`, come diag in Batch B): legge codice del repo e
  spawna il gateway LLM, rimuovere shell/sudo non deve abbassare il
  gate come effetto collaterale.
- Baseline ratchet abbassate ai valori misurati, mai alzate.

## Conteggi prima/dopo

| Misura | Prima | Dopo |
|---|---:|---:|
| Moduli shell_true | 28 | 26 |
| Moduli sudo | 7 | 6 |
| Ruff E722 globale | 180 | 141 |
| Ruff S602 globale | 93 | 57 |
| Ruff E722 system | 41 | 2 |
| Ruff S602 system | 37 | 1 |
| Mypy system errori/file | 166/15 | 166/15 |
| Mypy sentinel+code_agent | ignore-errors | 0 |
| Moduli system | 27 | 27 |
| Catalogo/componenti | 128/109 | 128/109 |
| Test manifest/in CI | 385/164 | 386/165 |

Test negativi mock/statici in
`tests/test_fase260_batch_d_sentinel_code_agent.py` (gate+coverage
CI): gate inerte/invalido senza subprocess/kill/rmtree registrati,
plan fuori allowlist/duplicati/chiavi extra rifiutati, autoheal
pianificato ma non triggerato saltato, rollback traversal/symlink/
contenuti ignoti rifiutato e rollback gated solo in tmp con
pre-backup 0700/0600, self-repair inerte, path traversal/sensibili/
symlink-escape rifiutati, review di default senza gateway, opener
Ollama senza proxy/redirect. Nessuna azione distruttiva reale e
stata eseguita per la verifica: evidenza mock/statica dichiarata.
Residui del blocco: BrowserUse sandbox wiring + Syncthing opener
(Fase261).
