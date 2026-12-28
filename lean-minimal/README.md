# lean-minimal — Fase 39

Progetto Lean 4 minimo e pinnato (`lean-toolchain`:
leanprover/lean4:v4.30.0), nessuna dipendenza, niente Mathlib.
Serve al server MCP `fangbridge-lean` (profilo matematica opt-in):
tool read-only diagnostics/goals/hover via LSP, build/run/search con
gate chiusi di default.

Stato 2026-12-22: toolchain **assente su local-host**, installazione
rinviata con evidenza (download ufficiale ~0,5 GB, RAM 3,4 GB):
vedi `docs/59-fase39-lean-lsp.md` e `docs/REGISTRO-SCARTI.md`.
Questo progetto e' baseline dichiarata, non verifica eseguita.
`.lake/` e' gitignored; rollback = rimozione dal profilo, i file
restano ordinari.
