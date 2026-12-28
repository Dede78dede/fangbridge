# 143 — Preparazione push finale

Data 2026-12-25. operator: prepara tutto per il push. Push vero solo dopo
recap e sua conferma esplicita. Repository example-owner/fangbridge:
verifica PRIVATE gia effettuata al primo push, non ripetuta salvo cambio
remote/repository o dubbio concreto. Pinning
docs/deepseek-pinning-monitor.md esclusa sempre da commit e push.

## Stato verificato prima del commit di preparazione

- Branch master, HEAD 3309e71, origin/master b6b5880.
- Ahead/behind 24/0; unica dirty pinning esclusa.
- Diff origin/master..HEAD: 136 file, +11066/-2570.
- Commit: vNext R0-R8 doc118-126, consolidamento/prova CodeWhale
  doc127-128, Fasi91-96/residui doc129-135, integrazione lazy/RAM/
  executor/autoanalisi/chiusura doc136-142.
- Questo commit di preparazione aggiunge doc143, allinea CI ai test
  Fase136-142 e aggiorna README/COESIONE/component-state/tool-catalog/
  cohesion docs80-143. Dopo il commit: 25 ahead, diff committato atteso
  137 file +11146/-2570, dirty solo pinning esclusa.

## Test finali pertinenti all-green

- Pytest quality-venv Python3.14.4: Fasi88-96, vNext118-126,
  Fase136-142 = 99 passed.
- MCP contract core-lite: PASS 3/3 (codebase-memory, Engram,
  fangbridge-contract; nessun tool chiamato).
- Cohesion findings [], componenti62, core-lite3.
- Discover audit entries76 live21/opt-in29/shadow11/blocked11/
  excluded4 findings [].
- E2E offline 8/8 PASS.
- Mypy src/fangbridge Success 112 file.
- SBOM deterministic check OK.
- Leak/secret scan diff origin/master scanned136 hits0 dopo doc143.
- Git diff-check origin/master..HEAD OK; pinning assente dal diff.
- CI allineata e subset locale rieseguito: 91 passed (vNext/Fasi91-96
  piu test Fase136-142),
  cohesion/discover/leak, wheel, ruff critico, coverage subset,
  mypy, SBOM, Sphinx. CI remota verificabile solo dopo push.

## Comando push dopo conferma operator

    cd /path/to/fangbridge
    git status --porcelain=v1 -uall
    git push origin master

Prima del push controllare che status mostri solo
docs/deepseek-pinning-monitor.md. Non usare add -A, non includere
pinning, non forzare.

## Verifica post-push e CI

    git rev-list --left-right --count origin/master...HEAD
    git status --porcelain=v1 -uall
    gh run list --branch master --limit 5
    gh run watch <run-id> --exit-status

Atteso ahead/behind 0/0, dirty solo pinning, CI quality verde. Se CI
rossa: leggere log, fix mirato, nuovo commit e push solo con gate
operator; non dichiarare successo dal solo push.

## Rollback

Prima del push: nessun rollback necessario, commit locali restano.
Dopo push, rollback non distruttivo con revert in ordine inverso dal
commit doc143 fino al blocco da rimuovere, poi push del revert solo
con conferma operator. Niente reset --hard/force-push senza decisione
esplicita. Pinning locale resta fuori in ogni caso.

## Gate residui non blocker push

Registrazioni Inferway/Malibu operator, outcome/A-B reali, merge DB
reale, DiffCI/Serena/Kokoro, attach MCP mid-session, coordinamento
doppio OOM killer e promozione shadow/live restano gate separati.
