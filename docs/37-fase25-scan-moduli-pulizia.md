# Fase 25 — Scan manuale moduli, directory e pulizia

Data: 2026-12-21. Nessun push. Backup pre-pulizia: `~/backups-fangbridge/fase25-20261221/pre.patch` su local-host.

## Inventario moduli Python

| Area | File .py | LOC | Byte | Note |
|---|---:|---:|---:|---|
| src | 57 | 7.291 | 269.739 | core FangBridge |
| mcp-servers | 192 | 26.258 | 1.216.152 | massa principale |
| hooks | 8 | 960 | 34.071 | gate/audit |
| automations | 18 | 925 | 39.065 | trovati F821 reali |
| scripts | 22 | 2.394 | 99.427 | utility/helper |
| Totale | 297 | 37.828 | 1.658.454 | sintassi AST: 0 errori |

Duplicati esatti: solo due `__init__.py` vuoti/equivalenti in src; nessun duplicato esatto nelle altre aree.

## Analisi statica prima della pulizia

- Ruff src: F401 69, I001 59, E722 39, E501 36.
- Ruff mcp-servers: W293 1111, E701 1038, E501 983, E702 726, E722 380, F401 187.
- Ruff hooks: 32 totali; gate E722/S602 verde.
- Ruff automations: F821 6 (`sys` mancante, `log` indefinito), F811 1.
- Ruff scripts: W293 157, F541 26, F401 15.
- Mypy src/fangbridge: 62 errori in 8 file; esempio import inesistente `llm_gateway_call` in memory_tiers.
- Bandit src+hooks: HIGH 4, MEDIUM 14, LOW 167.

Lettura manuale critica: moduli più grandi webui/server.py 969 LOC, message_submit_hook 370, alerting 329, memory_tiers 324; automations session_state/watcher letti e corretti.

## Pulizia applicata lotto 1

- Fix reali: import `sys` in `automations/fangbridge_session_state.py`; funzione `log()` in `automations/fangbridge_watcher.py`.
- Ruff safe fix F401/I001/W293/W291/F541/E401 in src/hooks/automations/scripts, esclusi `__init__.py`: 472 fix, 87 file.
- Nessuna cancellazione dati/moduli; mcp-servers non riformattati in massa in questo lotto per rischio/rumore.
- Verifica: fast suite 83 passed, 3 skipped; ruff gate hooks E722/S602 verde; py_compile automations corrette OK; git diff --check pulito.

## Inventario directory complete

Metadati soltanto per segreti/sessioni; nessun valore segreto o contenuto sessione letto.

| Directory | File | Dir | Byte | Contenuto dominante |
|---|---:|---:|---:|---|
| ~/.codewhale | 2.289 | 351 | 211.816.276 | binario previous update 150,9 MB, sessioni JSON/JSONL, catalogo modelli |
| ~/.deepseek | 9.086 | 1.792 | 2.126.468.937 | modello GGUF 986 MB, DB 187,5 MB, rust target, git pack, log |
| ~/.openfang | 514 | 296 | 110.705.698 | binario 66,3 MB, DB 41,2 MB, workspace markdown/jsonl |

Coerenza:
- `~/.codewhale`: runtime/config/sessioni/secret store nativi; config/settings 600 dopo pulizia permessi backup.
- `~/.deepseek`: repo FangBridge + legacy root letta da CodeWhale; symlink `.env` e `secrets.env` verso fonte unica segreti; docs 53 file top-level.
- `~/.openfang`: archivio/guscio spento; permessi directory portati a 700 e file non-binari a 600; binario resta 755.
- Legacy/rumore principali: update precedente CodeWhale, modelli locali, log storici, DB backup, rust target gitignored, documenti CEO/roadmap multipli da consolidare in lotto documentale.

## Residuo lotti successivi

1. mcp-servers: pulizia W293/E401/F401 a lotti per profilo promosso, test contratto dopo ogni lotto.
2. E722 bare-except: sostituzione mirata core/hook, mai massa cieca.
3. Mypy 62 errori/8 file: prima import inesistenti e tipi core.
4. Bandit HIGH/MEDIUM: revisione shell/subprocess con gate e input.
5. Documents legacy root/docs: indice unico, archivio versioni CEO/roadmap, registro scarti.
6. Spazio: decisione operator su previous update CodeWhale, modelli GGUF/ONNX, log storici e DB backup; nessuna cancellazione senza approvazione specifica.

## Git

Commit locale Fase 25, scan segreti staged, nessun push. Avanti su origin dopo commit: 8.
