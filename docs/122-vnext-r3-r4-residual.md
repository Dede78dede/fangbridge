# 122 — vNext R3/R4 residui sicuri

Data 2026-12-25. Nessun CodeWhale (divieto fino 2026-12-26), nessun push,
pinning esclusa.

## R3 orchestrator/recursive
Finding dimostrati: `fang_recursive.max_depth` non era ricorsione ma cap
sottotask, join sequenziali senza deadline globale, retry sintesi fuori
budget, ordine risultati non deterministico; `fang_orch` senza validazione,
limite concorrenza o deadline; orchestrator MCP senza handshake e capture
illimitata; manager deadlock eviction (`stop()` dentro `_lock`), doppio
warm `on_*`, `free_ram` shell, KeyError su argomenti mancanti.
Fix: `src/fangbridge/orchestrator_contract.py` (Deadline/cancel cooperativo,
RecursiveBudget max_subtasks/max_calls/deadline, ConcurrencyGate,
validazione/normalizzazione contratto). `fang_recursive` espone
max_subtasks/max_calls/deadline_s, `max_depth` alias deprecato dichiarato,
budget chiamate totale, deadline globale, risultati ordinati, status/workers.
`fang_orch` valida, max2 concorrenti con attesa coda limitata, timeout
handler = `outcome_unknown` (thread in-process non uccidibile in sicurezza,
slot rilasciato solo al ritorno). Orchestrator: handshake strict + run_bounded,
path traversal rifiutato, orchestrate deadline/cancel tra task.
Manager: eviction fuori lock, warm singolo, reap, validazione -32602,
RAM da /proc/meminfo.
Residuo: contract 20/20 moduli orchestrator legacy non riscritti; ognuno
resta dietro gate/contratto, promozione solo eval reale.

## R4 gate/chmod/evidence
`secure_db_permissions` dry-run default: DB personali Engram/memory/
fangbridge/tiered + wal/shm a 600 solo owner verificato, symlink rifiutati,
mode_before = rollback, nessun contenuto letto. CLI
`scripts/fang-memory-storage secure-permissions [--apply]|gate <action>`.
`data_lifecycle_gate`: merge/purge/ingestione transcript reali/vector
residente richiedono gate esplicito operator + backup verificato hash +
rollback + evidence counts/hash; la funzione valuta soltanto, non esegue.
Applicato su local-host dopo test: chmod 600 DB principali owner utente
(verifica mode/servizio nel recap commit); wal/shm possono essere ricreati
da servizi con umask 664, directory 775 e umask servizi restano residuo
da gate (restart non sicuro ora). Nessun merge/purge/ingestione/migrazione
reale. Rollback: revert commit + chmod mode_before registrati.
