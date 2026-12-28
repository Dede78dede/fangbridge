# 0016 — pulseengine: gate avvio/RAM superato, prototipo resta fuori repo

- Stato: Accettato
- Data: 2026-12-22
- Origine: ADR 0006 (D1), Fase 47, report docs/67

## Contesto

Prototipo MCP stdio Rust fuori repo (4 tool read-only) contro
baseline Python sullo stack reale `fang_mcp_common`, gate dichiarato
prima: avvio mediano < 50 ms e RSS < 15 MB con parità funzionale.

## Decisione

Gate **superato con margine** su local-host (30 run alternati):
Rust avvio mediano 3,213 ms e RSS 2,416 MB contro Python
85,967 ms e 12,730 MB (26,8x / 5,3x), parità 5/5. Build
`cargo -j1` 25,18 s, picco ~258 MB, binario 499 KB; cache crate
offline inutilizzabile (serde yanked), build online registrata.

Nessuna promozione automatica: prototipo resta in
`~/workspace/pulseengine-prototype`, nessuna wiring in
catalogo/profili/trigger, migrazione Rust resta non-fare (ADR 0009).
Promozione solo su decisione operator (Fase 48) con porting di un
tool reale, allineamento errore tool sconosciuto (-32602) e costo
secondo toolchain dichiarato.

## Conseguenze

Candidato dimostrato per server read-only leggeri dove avvio/RSS
contano; risparmio assoluto misurato ~83 ms e ~10,3 MB per server
banale. Senza decisione di promozione, costo di manutenzione zero
nel repo: solo numeri e registri.

## Conferma / riapertura

Conferma: numeri in evals/pulseengine_results.json e report
docs/67, test tests/test_fase47_pulseengine.py senza cargo.
Riapertura/promozione: decisione operator Fase 48 con tool reale
portato, parita errori e misura su quel tool; altrimenti
prototipo archiviato fuori repo senza manutenzione.
