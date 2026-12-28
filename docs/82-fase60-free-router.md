# Fase60 — FangBridge Free Router (micro2/micro3)

Router MCP stdlib che instrada le richieste verso il pool gratuito.

## File

- `mcp-servers/fangbridge_free_router.py` — router stdlib, riusa `fang_mcp_common.serve`.

## Tool

| Nome | Funzione |
|------|----------|
| `fang_free_chat` | chat via `FreePool.chat` (alias enum, `data_class` public/internal, `max_tokens`) |
| `fang_free_search` | `SearchSTT.search`, cache in-memory TTL 3600 (chiave sha256 query+max_results) |
| `fang_free_docs` | search-backed Tavily (`library + query + documentation`), nota Context7 profile web |
| `fang_free_stt` | solo `data_class=public`, file esistente <=25MB, `SearchSTT.transcribe` |
| `fang_free_guard` | guard chat breve (alias `guard`) |
| `fang_free_health` | `pool.stats()` + lista alias |

## Vincoli

- `SECRET` nel prompt → rifiutato (`{"error", "kind": "rejected"}`).
- Errori sempre `{"error", "kind"}`; mai segreti/log del prompt.
- `--list-tools` / `--help` / `--version` via `serve()`.
- `src` nel `sys.path`; import `fangbridge.*`.

## Test

- `tests/test_fase60_free_router.py` — contratto: 6 tool, schema <3200 chars,
  secret rifiutato, stt internal rifiutato, cache search (hit + contatore).
- `python3 -m py_compile` OK.
- `--list-tools` OK senza `PYTHONPATH` (6 tool, schema ~2176 chars).
