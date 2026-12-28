# Fase 16 — Demoni con metriche (2026-12-21)

Metodo: systemd user (cgroup MemoryCurrent/CPUUsageNSec), journal 24h,
connessioni `ss`, health endpoint, riferimenti codice. Nessuno spegnimento
applicato: decisioni ad operator dopo metriche. Nessuna unit failed/loop.

## Tabella demoni residenti

| Demone | Funzione | Stato | Mem cgroup | CPU cumulata | Journal 24h | Uso dimostrato | Raccomandazione |
|---|---|---|---|---|---|---|---|
| tui-bridge 4203 | Dashboard HTTP /status /sse | running, restart 0 | ~102 MB | 3677 s cgroup (36 s processo: figli/polling) | 66 | /status 200 lento ~3 s, 0 connessioni al controllo, BrokenPipe 16:44 | Candidato spegnimento riattivabile se operator non usa dashboard; costo più alto del gruppo |
| websocket 4204 | Bridge real-time | running | 2,8 MB | 0,4 s | 11 | Solo avvio + connessioni di test nostre | Candidato spegnimento riattivabile, costo quasi zero |
| batch | Code task autonome in-process | running | 1,2 MB | 0,3 s | 5 (solo avvio) | Nessun task osservato; code non alimentate da TUI | Candidato spegnimento riattivabile |
| idle | Orchestrator dopo 10 min inattività | running | 6,8 MB | 15,2 s | 59 | Rileva attività, reset idle; valore fuori TUI potenziale | Tenere in osservazione: unico con attività propria |
| Engram 7437 | Memoria HTTP core MCP | running | 6,5 MB | 9,3 s | 5 | Health 200 in 5 ms, usato da core MCP e fang-memory-search | Tenere |

## Timer attivi (tutti last result success)

hands, self-healing, sentinel, provider-health, cache-warmer (ogni ~30 min
effettivi nonostante descrizioni "5 minuti": override Fase 1), health,
log-analyzer, quota-optimizer (orari), jules (3h), vacuum/rule-learner
giornalieri. Journal 24h: hands/self-healing ~306 righe, sentinel 128,
provider-health 192, cache-warmer 96, health 34. CPU per run trascurabile
(0,1–0,5 s cumulati). Raccomandazione: tenere in osservazione; valutare
diradamento ulteriore solo se log/rumore danno fastidio. Timer not-found
gemini-monitor/switch/sync: riferimenti morti da pulire in fase confini.

## Strumentazione

`scripts/fang-daemon-metrics` (+ `~/bin/fang-daemon-metrics`): aggrega
systemd/journal/ss, nessun nuovo demone. Output verificato live.

## Criteri decisione

Osservazione 1–2 settimane con `fang-daemon-metrics`: se tui-bridge/
websocket/batch restano senza connessioni/task reali, spegnimento
riattivabile come OpenFang (disable, dati intatti, rollback enable).
Engram resta core. Idle/timer restano finché producono attività utile
fuori sessione; in caso contrario stessa sorte.

Commit locale, nessun push.
