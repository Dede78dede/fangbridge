# 0006 — D1 pulseengine prototipo fuori repo, migrazione Rust no

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 §2.7, decisione D1 approvata da operator

## Contesto

Toolchain rustc/cargo presente su local-host; server MCP Python
stdlib-only funzionanti; nessun collo di bottiglia dimostrato
CPU-bound in Python (colli reali: rete, contesto LLM, RAM modelli).
Un binario Rust MCP stdio non ha dipendenze runtime e parte in
millisecondi, al costo di secondo toolchain e build pesanti su
RAM 3,4 GB.

## Decisione

Si' a pulseengine come prototipo **fuori dal repo principale**
(workspace separato, Fase 47), 3-4 tool read-only, benchmark
avvio/RAM contro server Python equivalenti con soglia dichiarata
prima della misura. Promozione nel repo solo se guadagno misurato
sopra soglia, con nuovo ADR. **Migrazione Rust del progetto: non
fare** (vedi ADR 0009).

## Conseguenze

Apprendimento e misura senza contaminare il repo ne' raddoppiare
la manutenzione. Costo: tempo di build in finestre a basso carico
(`cargo build -j1`).

## Conferma / riapertura

Fase 47 riporta numeri avvio/RAM vs baseline Python. Sotto soglia:
scarto registrato, prototipo archiviato fuori repo.
