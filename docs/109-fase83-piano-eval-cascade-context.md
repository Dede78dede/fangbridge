# 109 — Fase83 piano post-Fase82: eval baseline + cascade/context shadow

operator conferma Fase83. Uso personale, local-host 3,3GB, token pay/free,
standalone operator, Muse certificatore opzionale. Nessun live/push senza gate.

## Piano operativo
A. Prova prompt v2: operator TUI oppure wrapper headless budget cap15k miss,
   max6 turni/4 tool, report PASS/FAIL/BLOCKED. Baseline v1: input412k,
   miss~50k, output12k, costo~0,13USD, 15 turni.
B. Eval harness personale: 31 task etichettati deterministic/free/Flash/
   Pro/critical/gate; metriche route, classe dati, miss cap, RAM/schema,
   latenza, outcome. Offline prima, provider reali solo campioni controllati.
C. Cascade shadow: regole -> free public/Flash -> verifier -> Pro reject/
   critical. Nessun dispatch automatico finche' eval reali non battono baseline.
D. Context compiler shadow: prefix stabile, checkpoint <=2000 char,
   tool-result compressi reversibili, output budget, exact retrieval.
E. Discovery/skill/memory quality, launcher/dashboard/sandbox, retrieval/
   voice/code solo gap misurati.

## Gate
Schema core netto non crescente; RSS residente <=150MB; token miss/task
-20% pari qualita' su outcome reali; zero INTERNAL/SECRET free/trial;
route accuracy baseline >=90%; exact retrieval; rollback; operator gate
live/push/spesa/registrazioni.

## Primo blocco implementato
`src/fangbridge/eval_cascade.py`, CLI `scripts/fang-eval-cascade`,
dataset `evals/fase83-personal-baseline.json`, test dedicati.
Shadow/no-dispatch: non cambia default CodeWhale, provider o MCP core-lite.

## Prova v2 preparata
Prompt `~/Downloads/PROMPT-AUTOANALISI-CODEWHALE-V2.md`. Wrapper plan:
`scripts/fang-codewhale-budget plan --phase autoanalisi-v2 --task explore
--data-class internal --cap 15000 --prompt-file ~/Downloads/PROMPT-AUTOANALISI-CODEWHALE-V2.md`
Run reale solo operator presente o sua conferma esplicita per consumo token.


## Prova v2 reale e conclusione Fase83 (2026-12-25)
Wrapper headless operator-autorizzato cap15k: exit0, 5 turni, input113240,
hit85248, miss27992, output12126, reasoning7936, durata223.5s, RSS224MB,
costo stimato ~0,089USD. PASS discover/audit/core MCP/git/skill/budget
plan free/observability; BLOCKED Engram/P1/report file per max-tool-calls
totale sessione esaurito e sintassi P1; FAIL cap15k superato e ledger
sottoconteggiato (7178 vs 27992) per aggregazione max-per-campo su usage
per-turno. Report `~/Downloads/AUTOANALISI-CODEWHALE-REPORT-V2.md`
ricostruito da Muse da stream/metadata.

Fix mirati: UsageAccumulator metadata>somma turn_usage>receipt uniche;
wrapper `--max-turns/--max-tool-calls` override e semantica tool totali;
prompt v2 sintassi P1 esatta/batch/riserva Engram-report; ledger fase
autoanalisi-v2 corretto a totali metadata. Cap resta stop a usage
osservato: una richiesta puo' superare residuo prima del receipt, quindi
non tetto monetario esatto. Fase83 chiusa shadow, nessun live/push.
