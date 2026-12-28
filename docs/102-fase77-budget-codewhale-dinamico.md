# 102 — Fase77 budget CodeWhale automatico/dinamico

Data: 2026-12-24. operator autorizza config/settings automatici dinamici.
Default CodeWhale invariato `deepseek-v4-pro`, core-lite 3, pinning
esclusa, nessun push, sudo/monitor invariati.

## Policy

Fonte unica `config/budget-policy.toml`:

- sessione fresca per fase, core-lite 3 verificato dal wrapper;
- cap cache-miss input **50.000/fase** configurabile (`--cap`);
- alert 70/90/100% in `~/.local/state/fangbridge/`, ledger SQLite 600
  solo metadati, checkpoint compatti 600 con hash prompt, mai prompt/
  segreti;
- scala dinamica residuo: >=70% pieno, 30-70% x0.75, <30% x0.50
  turn/tool/output, reasoning high->low salvo critical;
- routing per-run: explore public OpenRouter free, explore internal
  DeepSeek Flash, execute Pro low, critical/review Pro high;
  internal/secret mai provider trial/free;
- prompt >=12.000 caratteri: compressione Fase72 automatica nel wrapper;
- istruzione budget appesa per-run: grep/chunk, output tool mirati,
  checkpoint micro-step, stop a budget basso.

## Enforcement reale e limiti

| Percorso | Enforcement |
|---|---|
| `scripts/fang-codewhale-budget run` headless | **duro**: provider/modello/reasoning/`--max-turns`/`--max-tool-calls`, rifiuto pre-lancio a cap esaurito, parsing stream-json usage, SIGTERM process-group a cap raggiunto, ledger/alert/checkpoint |
| CodeWhale TUI interattivo | **soft**: config nativa compaction/workshop/subagent stretti + hook budget turn_end/message_submit ledger/alert/istruzione checkpoint; schema deny TUI non provato, nessun blocco inventato |
| Subagent CodeWhale | config max_concurrent 2, explorer/general/worker Flash, review Pro; usage subagent incluso solo se riportato negli eventi/hook |

Usage stream-json puo' essere cumulativo o per-turno: wrapper usa max
per campo (stima conservativa anti-doppio-conteggio), quindi stop puo'
avvenire a soglia osservata, non garantisce tetto monetario esatto.
Costo USD non calcolato senza tariffa/saldo nel ledger.

## Config nativa applicata

Backup timestamped `~/.codewhale/config.toml.bak-fase77-*` e
`settings.toml.bak-fase77-*` (600). Valori effettivi verificati con
`codewhale config list`/`config doctor`:

- context l1/l2/l3 48k/96k/144k, seam Flash, verbatim 3 turni;
- auto_compact 55%;
- workshop large 2048, exec/grep 1024, web 4096 token;
- subagents max_concurrent 2, search max_subagents 2;
- reasoning config low (wrapper alza high solo critical/review);
- hook budget turn_end + message_submit aggiunti, hook esistenti intatti.

Rollback: ripristinare backup fase77 config/settings, rimuovere hook
budget da config, revert commit Fase77. Ledger/checkpoint fuori repo
restano metadati 600, cancellabili da operator.

## Uso

```bash
scripts/fang-codewhale-budget plan --phase fase77 --prompt "analizza ..."
scripts/fang-codewhale-budget run --phase fase77 --task execute \
  --permission-mode plan --prompt "..."
scripts/fang-codewhale-budget status --phase fase77
scripts/fang-codewhale-budget simulate --phase test --cache-miss 51000
# override solo gate operator:
scripts/fang-codewhale-budget run --phase fase77 --override-budget --prompt "..."
```
