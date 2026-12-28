# Fase 8 — Residuo 63 file runtime/confini (2026-12-21)

## Esito
- Prima: **63** voci `git status -uall` (7 tracciate modificate, 56 untracked). HEAD iniziale `fdb6b82`.
- Dopo: **0** voci. Working tree pulito. Nessuna cancellazione dati, nessun push.
- Commit locale: `631deaa chore(git): Fase 8 residuo runtime gitignore, sorgenti deploy e note` (15 file, scan segreti staged pulito), più commit del presente report.

## Inventario e classificazione
- **data/ stato/cache/registry rigenerabili** (la massa, ~51 voci): JSON/JSONL/HTML/NPY generati da codice FangBridge (skill_registry 2,5 MB, rag_index, codegraph, meta_registry, health/cache/briefing/decisioni...), dotfile di stato (`.master_hash`, `.turn_counter`, `.bg_services_started`), `data/pipelines/*.json`, `data/sync/*.jsonl`. Uso codice dimostrato per i registry principali (grep: skill_registry 26 file, codegraph 10, rag_index 4): sono output rigenerabili, non sorgente.
- **Tracciati runtime rimossi dall'indice** (`git rm --cached`, file intatti su disco): `data/predictive_history.json`, `data/sync/shared_ch.jsonl`, `data/sync/test_consumer.jsonl`, `file-frecency.jsonl`, `tasks/runtime/state.json`.
- **Report generati**: `final_test_report.txt`, `test_100percent.txt` (maggio 2026) → gitignore mirato.
- **Sorgenti committate**: `notes.txt` (note operative, incl. decisione Oracle bloccato), `data/fangbridge.yaml` (config gateway, solo `key_env` riferimenti, nessun valore segreto), `verify_all.sh`.
- **Confini deploy committati in posto come sorgente**: `hf-space/` (4 file, WebUI Gradio per HuggingFace Space, token solo da env) e `oracle-cloud/` (2 file, setup ARM, in attesa credenziali secondo notes.txt). Sono sottoprogetti di deploy, non runtime: restano nel repo privato come sorgente, deploy separato.

## Archivio consultabile
`~/backups-fangbridge/fase8-residuo-20261221/` (700/600, SHA256 verificati): `residuo-63.tar.gz` 757 KB snapshot completo dei 63, `inventario-63.txt`, `tracked-diff.patch`, README con ripristino. Originali restano su disco: gitignore non cancella.

## Gitignore aggiunte
`data/*.json`, `data/*.jsonl`, `data/*.html`, `data/*.npy`, `data/turn_briefing.md`, `data/pipelines/*.json`, `data/sync/*.jsonl`, dotfile stato data, `/final_test_report.txt`, `/test_100percent.txt`. I playbook data già tracciati restano tracciati (gitignore non li tocca).

## Scan segreti
Pattern alta confidenza (sk-, ghp_, AKIA, private key, api_key/token con valore) sui 63: **0 hit**. Scan staged pre-commit: pulito.

## Decisioni residue
Nessuna sul residuo git. Aperti generali: push commit Fase 8 (approvazione operator), rotazione chiavi, revoca sudo, ExampleISP via intestatario.
