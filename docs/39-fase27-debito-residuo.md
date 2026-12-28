# Fase 27 — Debito residuo E701/E501/E722, mypy, bandit (2026-12-21)

Nessun push. Backup pre-fase: `~/backups-fangbridge/fase27-pre/repo-head.tar.gz` (700/600).
Metodo: valutazioni incrociate su copia prima del formatter; in dubbio registrato senza modificare.

## Conteggi prima → dopo

| Ambito | Prima | Dopo |
|---|---|---|
| mcp-servers E701/E702/E501/E722/I001/F401 | 1037/725/983/379/223/184 = 3531 | 499/313/516/232/6/7 = 1573 |
| Progetto (mcp+src+hooks+automations+scripts) | 1117/752/1094/451 + I001/F401 ~389 fixabili | 579/340/628/232/11/11 = 1801 |
| Server promossi (78 file profili attivi) | E701 538, E702 412, E501 535, E722 147 | solo E501 68 |
| mypy src/fangbridge | 62 errori / 8 file | 1 errore / 1 file |
| bandit src+hooks HIGH/MEDIUM | 4 / 14 | 0 / 0 (LOW residui non in ambito) |

Residuo E701/E702/E501/E722 concentrato nei server esclusi/non promossi: non formattati per scelta (diff non giustificato su codice escluso, registro scarti Fase 23).

## Interventi

- **Formatter sicuro**: `ruff format --line-length 88` solo sui 78 file dei profili attivi, dopo prova su copia (E701/E702 azzerati, E501 535→68, compile ok). Contratto profili riverificato 94/94.
- **I001/F401**: 375 fix automatici sicuri, esclusi `__init__.py` (re-export potenziali; residuo 11/11 in gran parte lì).
- **E722**: `except:` → `except Exception:` in promossi/src/hooks/automations/scripts (69 file): non cattura più KeyboardInterrupt/SystemExit, comportamento errori invariato.
- **mypy**: annotazioni `dict[str, Any]`, ritorni mancanti, `DEFAULT_RULES` tipizzato, `remaining` float, pkexec `text=True`. Bug latente chiarito: `_create_tables` ritorna la connessione, annotato `sqlite3.Connection`.
- **bandit HIGH**: `collect_timers` senza shell (lista argv); `_sh` alerting/metrics e sudo_manager con `# nosec B602` giustificato (costanti interne con pipe / comando sudo esplicito con gate L1 a monte).
- **bandit MEDIUM**: B310 urlopen localhost/provider configurati e URL https costante HuggingFace (`# nosec B310`); B608 tabella da whitelist costante; B104 dato atteso/default config.

## Registrati senza modificare (dubbio → decisione operator)

1. **mypy residuo 1**: `memory_tiers._llm_extract` importa `llm_gateway_call` inesistente in `core/gateway.py` (solo `_sync_call`/`_best_free` privati, nessuna API pubblica). Fallback attuale: ritorna `prompt[:100]`. Wiring da progettare, non inventato.
2. **Bind WebUI 0.0.0.0** default in `config_loader`/`webui/server.py`: cambio a 127.0.0.1 è decisione operator (accesso LAN sì/no), marcato nosec B104 con riferimento Fase 27.
3. **E501 promossi 68**: righe lunghe residue (stringhe/URL) non spezzate dal formatter; cosmetico.
4. **Debito server esclusi**: E701 499, E702 313, E722 232 ecc. restano finché esclusi; riattivazione richiede prima formatter+test (registro scarti).

## Verifiche

- Contratto profili core/coding/memoria/web/proattivo/nicchia/telefono/privilegiato: **94/94 pass**.
- Fast suite CI: **83 passed, 3 skipped**.
- bandit `-ll` rc=0; compileall src+hooks ok; `git diff --check` pulito.
- Coesione: sezione Fase 27 aggiunta a `docs/MATRICE-COERENZA.md`.

## Git

Commit locale Fase 27, scan segreti staged pulito, nessun push (avanti 10 su origin dopo commit).
Rollback: `git revert <commit>` o ripristino da backup pre-fase.
