# Fase 17 — Demoni selettivi + sperimentali lotto 1 (2026-12-21)

Decisione operator: tenere solo Engram e idle; a ogni fase testare un lotto dei 97 MCP sperimentali.

## Demoni
- Stop+disable riattivabili: `fangbridge-tui-bridge`, `fangbridge-websocket`, `fangbridge-batch` → inactive/disabled, porte 4203/4204 chiuse.
- Attivi: `fangbridge-idle` active/enabled, `engram-http` active/enabled, health 7437 ok.
- RAM disponibile 1524→1618 MB dopo spegnimento; load in calo tendenziale.
- Rollback: `systemctl --user enable --now fangbridge-tui-bridge.service fangbridge-websocket.service fangbridge-batch.service`
- Timer attivi elencati (cache-warmer, hands, health, jules-scheduler, log-analyzer, provider-health, quota-optimizer, self-healing, sentinel, vacuum, rule-learner): nessuno spento, nessuna evidenza sufficiente né legame esclusivo a bridge/batch.

## Sperimentali lotto 1/97 — test contratto
Initialize + tools/list, timeout 15 s, env senza segreti, nessun tool chiamato. **19/20 pass.**

Pass (tool): hands 5, memory 3, ponytail 1, semantic-cache 3, tokenflux 1, master-index 2, google 7, geocoding 2, ollama-functions 2, it-en-dict 1, db 15, diag 2, contract 3, skill-tracker 4, mem-context 3, doctor 1, chrome-manager 5, circuit-breaker 5, zero-cost 2.
Fail: `chrome-devtools` timeout 15 s (probabile attesa browser/npx; non integrabile così com'è).

## Valutazione integrazione
- Candidati profilo coding/ops: diag, doctor, contract, circuit-breaker, master-index, skill-tracker — leggeri, utili, rischio basso.
- Candidati memoria: memory, mem-context — valutare sovrapposizione con Engram prima di attivare.
- Valore ma rischio/segreti: google (auth/dati personali, profilo privilegiato), db (scrittura SQLite, profilo dedicato), chrome-manager (controllo processi, privilegiato).
- Nicchia zero-costo: ponytail, semantic-cache, tokenflux, ollama-functions, zero-cost, it-en-dict, geocoding — opt-in sperimentale, non core.
- hands: orchestrazione duplicata rispetto a subagenti nativi CodeWhale, non promuovere.
- Catalogo aggiornato con `_contract_test` per i 20, backup in `~/backups-fangbridge/fase17-20261221/`. Restano 77 sperimentali da testare a lotti.
