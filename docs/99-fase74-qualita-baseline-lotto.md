# 99 — Fase74 qualita' codice: baseline AST + lotto fix sicuro

Data: 2026-12-24. Sequenza Fasi71-76 autorizzata operator, Muse diretto,
nessun push/live/default, pinning esclusa per sempre. Niente big-bang.

## L0 baseline misurata su local-host (pre-fix, HEAD 6e28beb)

Scanner `src/fangbridge/quality_baseline.py` + `scripts/fang-quality-baseline`
(AST stdlib read-only, nessun valore sorgente stampato) su
`src/fangbridge hooks scripts automations`: **136 file, 18.308 LOC,
850 funzioni (213 non annotate), except totali 327 (bare 1, broad 238,
pass 107), subprocess 116 (senza timeout 24, shell=True 25), Any 310,
type:ignore 38, nosec 15**. Denominatore dichiarato: mcp-servers esclusi
da questa baseline (debito storico separato, lotti futuri per profilo
attivo). Limite scanner: timeout via wrapper/**kwargs e
Popen.communicate(timeout=...) non rilevati; flagged = candidati manuali.

Classificazione: P0 except bare/broad-pass in percorsi attivi recenti e
subprocess senza timeout in codice core; P1 typing moduli toccati;
P2 stile residuo mcp-servers (non in questa fase).

## Lotto sicuro applicato (comportamento invariato, testabile)

1. `scripts/fang-fase70-canary-mcp.py`: `except:` nudo (unico bare della
   baseline) -> `except (ValueError, TypeError): continue`. Stesso
   comportamento su JSON malformato, non cattura piu' KeyboardInterrupt.
2. `src/fangbridge/core/wikillm.py`: timeout espliciti sulle 5 chiamate
   git senza timeout (init/add/commit: 30 s; commit in `_commit`: 30 s).
   Argv lista gia' presente, nessun shell. subprocess_no_timeout del
   file: 5 -> 0.
3. `src/fangbridge/skill_registry.py`: `except OSError: pass` (2) ->
   assegnazione esplicita vuota con commento (body/excerpt assenti =
   manifest senza corpo, comportamento identico).
4. `src/fangbridge/proxy_shadow.py` e `src/fangbridge/retrieval.py`:
   chmod 0600 best-effort via `contextlib.suppress(OSError)` invece di
   except/pass; usage non parsabile -> tokens esplicitamente None.
5. `src/fangbridge/capability/policy.py`: audit fail-open esplicito con
   `return` invece di pass (l'audit non blocca mai il percorso principale).

Nessun refactor architetturale, nessun cambio fail-open/fail-closed,
nessuna cattura nuova di KeyboardInterrupt/SystemExit/CancelledError.

## Verifica

local-host 2026-12-24: scanner post-fix su 140 file (inclusi moduli Fasi71-74)
except_bare 0, except_pass 107->101, subprocess_no_timeout 24->19,
shell_true 25 invariato dichiarato. Test: unittest lotto+moduli toccati
19 passed (fase74/69/65/63/shadow-embed), pytest venv wikillm+capability
18 passed. Secret scan diff: 0 segreti reali. Residuo dichiarato:
except_broad/pass e shell=True restano nei moduli legacy/automations/
webui: lotti futuri ordinati per percorso attivo, mai in massa.
Rollback: revert commit Fase74.

## Gate futuri

L1 except P0 hooks attivi con characterization test; L2 subprocess
timeout automations/scripts; L3 typing cricchetto moduli toccati +
message_submit_hook; L4 stile mcp-servers attivi. Semgrep/DiffCI solo
via gate Fase73.
