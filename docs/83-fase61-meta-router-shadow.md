# Fase61 — Meta-Router Hardening Shadow

Decisione shadow senza dispatch/cache: `fang_shadow_decision` risolve la
rotta e restituisce candidati+gate senza mai eseguire il tool. Fix del bug
in `_pick_tool` segnalato da Muse.

## Bug corretto

In `_pick_tool` il `return None` era stato inserito **prima** dei rami
`fangbridge-mcv` / `fangbridge-rag` / `fangbridge-decide` / `fangbridge-arxiv`
e del fallback registry, rendendoli irraggiungibili (il router avrebbe sempre
ritornato `None` per quei server, bloccando il dispatch).

Correzione: rami noti ripristinati nella posizione corretta; il fallback
primo-tool (`tools[0]` / `"unknown"`) è stato **eliminato** e sostituito da
`return None` a fine funzione. Server ignoto/non gestito → `None` (nessun
primo-tool arbitrario).

## Comportamento atteso

- `fangbridge-rag` → `rag_query` (`rag_index` se "indicizza"/"index").
- `fangbridge-mcv` → `fang_debate`; `fangbridge-decide` → `fang_decide`;
  `fangbridge-arxiv` → `arxiv_search`/`arxiv_details`/`arxiv_recent`.
- Server ignoto → `None` → `call_server` risponde `"No tool dispatch"`.
- Gate preventivo eseguito PRIMA di cache e routing (invariante F1-02/03).
- `fang_shadow_decision` non chiama mai `call_server` (nessun dispatch).

## Test

`tests/test_meta_router.py` (6 test):
- `test_pick_tool_unknown_returns_none` — server ignoto → `None`.
- `test_pick_tool_rag_query` — `fangbridge-rag` → `rag_query` / `rag_index`.
- `test_pick_tool_known_branches_reachable` — regressione rami noti (mcv/
  decide/arxiv) raggiungibili.
- `test_fang_call_gate_deny_before_cache` — gate prima della cache.
- `test_fang_shadow_decision_*` — decisione shadow senza dispatch, data_class
  secret/public, outcome `unknown`.

Risultato: **6 passed**.

## Rischi residui

- `fang_shadow_decision` restituisce `confidence` "media"/"bassa" (euristica
  sulla presenza di intents) e `outcome` sempre `"unknown"` — nessun consumo
  reale, solo hardening del routing.
- Il fallback primo-tool rimosso significa che server presenti nel registry
  ma privi di ramo esplicito in `_pick_tool` ora restituiscono `None`
  (regressione intenzionale: niente dispatch arbitrario). Eventuali server
  che dipendevano dal fallback vanno mappati esplicitamente.
- Test eseguiti via `python3.14 -m pytest` con `PYTHONPATH` verso
  `~/.local/lib/python3.13/site-packages` (pytest 9.0.3 installato per 3.13;
  il launcher `~/.local/bin/pytest` punta a `python3` 3.14 senza pytest).
