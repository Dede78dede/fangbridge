# 135 — Residui Fasi91-96, test finale all-green, preparazione push

Data 2026-12-25. operator: risolvere residui, recap bloccanti, test finale
effettivo pass all green, aggiornare documenti/metadati/flag/config,
preparare push. Push vero solo conferma operator dopo recap; pinning
`docs/deepseek-pinning-monitor.md` esclusa sempre. Verifica PRIVATE
fangbridge gia fatta al primo push: non ripeterla salvo cambio
remote/repo o dubbio concreto (chiarimento operator 2026-12-25).

## Matrice residui

| Fase | DONE dimostrato | BLOCKED motivazione verificabile | SCARTATO |
|---|---|---|---|
| 91 provider | Inferway/Malibu adapter/eval shadow PUBLIC, alias separato, sequenza registrazione; freelm isolato pin/hash | Account/chiavi Inferway/Malibu solo operator, chiavi assenti; quota/tool reali post-signup | APInex top-up, Malibu INTERNAL, keyless anonimo |
| 92 outcome/A-B | Ledger privacy-safe, A/B deterministico, import 11 run reali, cascade/context shadow | Campioni >=25/variante e qualita reali richiedono uso nel tempo; promozione gate operator | Outcome inventati, LLM router sempre attivo |
| 93 discovery/skill/memory | Trigger skill derivati, cache trust-policy-registry, merge plan/apply-copy 86 insert integrity ok reali intatti | Apply DB reali/purge/transcript/vector: dati personali, beneficio non dimostrato, gate operator | Vector residente, auto-install skill |
| 94 standalone/TUI | Checkpoint 70/90/100, launcher loopback, sandbox/quota, standalone | TUI hard-stop non esposto CodeWhale; verifica umana frontend/RAM operator | Dashboard secondo stato/daemon |
| 95 retrieval/voice/code | freelm/jscpd/markitdown opt-in isolati misurati; DiffCI backtest30 exit0; Serena riprova | Kokoro Python<3.14 vs 3.14; DiffCI FULL/UNSAFE; Serena RAM FAIL; freelm A/B live pending | PyTorch residente, Serena core, DiffCI promotion |
| 96 qualita/sicurezza | Mypy Success109 venv coerente, lock hash, SBOM, CI SHA, soak3/3, restore drill, ResourceWarning fix | CI remota dopo push; soak lungo/restore reale/maintenance temporali gate/tempo | Monitor/failover rete, rotazione segreti senza evidenza |

## Test finale all-green subset pertinenti

- pytest quality venv Python3.14: Fasi91-96 + vNext118-126 +
  Fase77/83/86/87/88/89/90 = 80 passed (dopo fix test Fase89 doc/stato).
- MCP contract PASS 61/61.
- Cohesion findings [], discover audit findings [], E2E offline 8/8.
- Mypy src Success 109 file; SBOM check ok; leak scan origin..HEAD
  hits0; diff-check ok pinning esclusa.
- Soak bounded E2E 3/3 success p50 1512ms; restore drill ok.
- Skip/blocked esterni separati: provider live, Kokoro, DiffCI/Serena
  promotion, CI remota, outcome reali sufficienti. Non falsificati PASS.

## Prova CodeWhale finale

Wrapper Flash low off-peak cap18000, plan/read-only, max3 turni/4 tool:
input51622 hit38656 miss12966 output2492 reasoning1374, costo stimato
~0,0036 USD. CodeWhale ha letto registry/component-state e dichiarato
91/95 BLOCKED, 92/93/94/96 PASS shadow/live/opt-in; limite onesto:
plan mode non ha eseguito batch shell/test, docs129-134 non verificati
da lui. Nessun file modificato, segreti/.env non letti.

## Preparazione push

Commit locali Fasi91-96 doc129-135 sopra vNext/doc128; HEAD/ahead/diff
stat nel recap chat finale. Comando dopo conferma operator:
`git push origin master` da /path/to/fangbridge, pinning dirty
esclusa non committata. Rollback revert doc135..129 poi vNext.
NO-GO push finche operator conferma dopo recap.
