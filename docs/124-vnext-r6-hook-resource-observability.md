# 124 — vNext R6 hook/resource/observability

Data 2026-12-25. Nessun CodeWhale/monitor residente/push, pinning esclusa.
Hook fail-open dichiarato resta: mai bloccare operator, ma bounded.

## Finding e fix
- Audit rotation morta: `Path.with_suffix(".jsonl.1")` solleva ValueError,
  ingoiato dal fail-open. Fix `hook_runtime.rotate_if_large`.
- message_submit: SQLite creava DB se assente, LIKE senza filtro deleted e
  senza escape, `recent_errors` leggeva intero log, route tmp fisso race,
  skill slice non atomica, payload stdin illimitato/tipo non verificato,
  eccezioni main non fail-open. Fix sqlite_ro URI-escaped, deleted+escape,
  tail_jsonl bounded byte, atomic_write_json unico 600, read_stdin_json
  cap 1MB, deadline 2s, resource_snapshot /proc senza subprocess.
- health_refresh: loop attesa worker senza deadline (hang possibile),
  env completo processo (segreti) ai server probati, args non validati.
  Fix deadline nel loop, env least-privilege PATH/HOME/LANG+config esplicita,
  args list[str].
- turn_end: consolidamento creava tiered DB, caricava tutti i fatti,
  RAG subprocess capture illimitata senza bounded runner, preload non
  atomico, nessun deadline globale. Fix no-create, LIMIT 500, run_bounded,
  atomic write, deadline 10s tra fasi.
- budget_hook stdin bounded. Observability: SELECT senza LIMIT, URI path
  non escapato, conversioni int/float crash su dati sporchi, days non
  clampato, cost_eur 0.0 falsa precisione. Fix MAX_ROWS 50k, quote URI,
  safe conversion, days 1..90, cost_eur null unknown dichiarato.
- `src/fangbridge/hook_runtime.py` condiviso: atomic/tail/ro/rotate/stdin/
  resource/safe numeric. Nessun daemon/monitor nuovo; snapshot on-demand.

Residui: hook legacy on_error/subagent restano observer fail-open con
payload non bounded a monte CodeWhale; OTel/Grafana residenti esclusi
roadmap117. Rollback revert commit.
