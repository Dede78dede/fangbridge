# 219 — Promozione INTERNAL discovery complessa, eccezione latenza assoluta

Data 2026-12-28. Decisione operator: "Promuovi INTERNAL discovery
complessa", accettando +1,4ms/query contro -80,9% token contesto
(doc216, 10 coppie zero-pay, qualita/turni pari, critici0).

## Semantica onesta (gate non fudgiato)

- `eligible=false` resta: latenza relativa +32,9% supera soglia10%.
- `promoted=true`, `promoted_by="operator"`,
  `promotion_exception="latency_absolute_ms"`,
  `evidence_latency_absolute_ms=1.4`, `latency_exception_max_ms=2.0`.
- Runtime `classify`: solo lane local_internal + capability atlas-max3
  (tool occasionale/complesso, >8 parole) riceve
  `promotion_cell=internal_complex_discovery`,
  `execution=promoted_cell`. INTERNAL semplice/git resta
  bypass/deterministic; SECRET blocked; critical zero-pay invariato;
  mode globale shadow, nessun default CodeWhale cambiato.
- `promotion_gate`: riporta `latency_absolute_median_ms`,
  `eligible` invariato, `eligible_with_exception` e `promoted` veri
  solo se tutti gli altri check passano e assoluta mediana <=2,0ms.
- Rollback: `promotion_cells.internal_complex_discovery.promoted=false`
  poi core-lite + CLI broker; cache Atlas resta (hit 29-35ms).
