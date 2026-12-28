# Fase62 — mcp-common: params non-oggetto non abbattono il server

Lotto singolo P1 su `mcp-servers/fang_mcp_common.py` (area mcp_common):
una richiesta JSON-RPC con `params` non-oggetto (array o altro) faceva
crashare il loop stdio con `AttributeError` (`'list' object has no
attribute 'get'`), uccidendo il server MCP. Ora risponde `-32602 Invalid
params` e il loop resta vivo.

## Baseline (Step1) — HEAD 3f11c22

Conteggi su `src/` + `mcp-servers/` (281 file `.py`), script Python
(ast + regex, riproducibile):

| Metrica | Valore |
|---|---|
| LOC totali | 52193 (non vuote: 45849) |
| `except ...: pass` | 317 |
| `except Exception:` (broad) | 816 (di cui bare `except:`: 232) |
| subprocess senza `timeout=` | 83 |
| funzioni > 80 righe | 46 |
| `TODO` | 2 |

Funzioni >80 righe più rilevanti nelle aree del lotto:
`fangbridge_meta_router.py:1988 _handle_impl` (315),
`fangbridge_meta_router.py:1084 fang_recursive` (115),
`free_pool/pool.py:115 chat` (102). Nessuna subprocess senza timeout nelle
quattro aree (free_pool/search_stt/mcp_common/meta-router usano timeout o
urllib con `timeout=`).

Nota: questo lotto non incide sui sei contatori globali (non rimuove
`except: pass` né subprocess; è hardening di un path che crascha, non
coperto da quelle metriche). Le metriche baseline restano invariate.

## Lotto scelto (Step2)

Bug: in `_serve_dispatch`, `params = req.get("params") or {}` assumeva
sempre un dict. JSON-RPC ammette `params` anche come array (positional);
con `params: [1, 2]` il successivo `params.get(...)` solleva
`AttributeError` **fuori** dal try/except (che copre solo la chiamata
handler), quindi `serve()` esce dal loop stdin → server morto.

Fix: helper `_params_of(req)` — `{}` se assente, il dict se oggetto,
`None` se presente ma non-oggetto. `_serve_dispatch` risponde `-32602
Invalid params` quando `None`; `_initialize_response` usa la stessa
normalizzazione (protocolVersion di default, nessun crash).

Riproduzione pre-fix (verificata):

```text
tools/call params=[1,2] -> CRASH AttributeError 'list' object has no attribute 'get'
initialize params=[1,2]  -> CRASH AttributeError
```

Post-fix: `-32602 Invalid params: object expected` e server ancora
responsivo alla richiesta successiva.

## Test (Step3)

`tests/test_fase36_mcp_common.py` esteso con classe
`TestFase62ParamsNonOggetto` (unittest, 2 test):

- `test_params_non_oggetto_non_crasha` — `tools/call` con `params` array
  → `-32602`, loop vivo (richiesta successiva servita).
- `test_initialize_params_non_oggetto` — `initialize` con `params` array
  → nessun crash, protocolVersion di default `2025-11-25`.

Comandi e esito:

- `python3 -m unittest tests.test_fase36_mcp_common.TestFase62ParamsNonOggetto`
  → **2 passed**.
- Regressione: le 9 funzioni pytest-style preesistenti del file eseguite
  manualmente (import + chiamata) → tutte **OK** (nessuna rottura).
- `python3 -m py_compile mcp-servers/fang_mcp_common.py
  tests/test_fase36_mcp_common.py` → **OK**.
- `mypy`: **non disponibile**. `~/.local/bin/mypy` fallisce con
  `ModuleNotFoundError: No module named 'mypy'`; il pacchetto mypy 2.1.0
  installato in `~/.local/lib/python3.13/site-packages` non importa sotto
  Python 3.14 (`ModuleNotFoundError: No module named 'librt.internal'`,
  build per 3.13). Mypy quindi non eseguito (vincolo ambiente, non
  modifica al codice).

## Debito residuo

- `_serve_dispatch` resta protetto solo per il path `params`; altri rami
  non-handler (es. `build_tools_list` su `tools/list` con `tools`
  malformati) derivano dalla config, non da input, e non sono coperti da
  una rete di sicurezza a livello di loop. Se in futuro si vuole un
  server stdio "never-die", aggiungere un try/except di ultima istanza in
  `serve()` con risposta `-32603 Internal error`.
- Le metriche globali (broad except 816, except-pass 317, subprocess-no-
  timeout 83, funzioni >80 46) restano un debito aperto: ridurle richiede
  lotti dedicati, esclusi da questa fase.
- `run_legacy_loop`/`_legacy_dispatch` usa `req.get("id", 0)` nel ramo
  `except Exception` (id `0` invece di `null` per richieste senza id):
  incoerenza JSON-RPC minore, lasciata fuori da questo lotto.

## Rollback

`git checkout 3f11c22 -- mcp-servers/fang_mcp_common.py
tests/test_fase36_mcp_common.py` (o `git revert <commit-fase62>`).
Nessuna migrazione, nessun file di stato: il fix è puramente in-process.

## Secret scan (diff)

Scan del diff Fase62 (96 righe aggiunte/modificate, solo i due file del
lotto) con i pattern canonici (PRIVATE KEY, `ghp_`/`gho_`/`ghu_`/`ghs_`/
`ghr_`, `xox[baprs]-`, JWT `eyJ...`, `AKIA`, `sk-...`, `Bearer ...`,
`api_key=`): **nessun match**. Nessun segreto nel diff. Per policy i
segreti sono riferiti solo per nome (es. `TAVILY_API_KEY`,
`GROQ_API_KEY`), mai per valore; default Pro invariato.

## LIVE

- HEAD di partenza: `3f11c22` (Fase61), unico modificato pre-esistente:
  `docs/deepseek-pinning-monitor.md` (escluso da questa fase, non
  committato).
- File Fase62 toccati: `mcp-servers/fang_mcp_common.py`,
  `tests/test_fase36_mcp_common.py`, `docs/84-fase62-mcp-common-params.md`.
- Nessun push; commit locale solo dei file Fase62.

## CHECKPOINT

- [x] Step1 baseline (6 metriche + top funzioni lunghe).
- [x] Step2 lotto P1 implementato (params non-oggetto → -32602).
- [x] Step3 unittest 2 passed + py_compile OK + mypy non disponibile
      (documentato).
- [x] Step4 doc84, secret scan diff pulito, commit locale (vedi hash in
      coda).
