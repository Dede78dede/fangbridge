# Fase206 Allocatore corsie fase1 shadow (2026-12-28)

operator: roadmap allocatore corsie, gate promozione beneficio >=10%
se nessuna regressione di altro genere. Zero credito pay dichiarato.

Implementato shadow osservabile, nessun cambio default CodeWhale:
- `config/lane-allocator.toml`: mode shadow, zero_pay true, gate 10%,
  min 10 coppie, tolleranza qualita 0.05, latenza max +10%.
- `src/fangbridge/lane_allocator.py`: classificatore deterministico
  bypass/deterministic/free_public/local_internal/pay_critical/
  blocked_secret; SECRET mai free/web; INTERNAL mai free; meta-router
  solo tool occasionale Atlas max3; Engram max3; contesto <=500 token.
- Evidence pack minimo cappato 300 token con hash exact handle.
- Free-pool economico: Inferway volume/scadenza, Baseten trial mirato,
  Malibu fallback, Manus asincrono; deterministico prima del free.
- `scripts/fang-lane plan|evidence|gate|status`; `--record` ledger
  JSONL 600 solo hash/metadati, mai prompt.
- Gate promozione per cella: beneficio mediano appaiato cache-miss
  >=10%, qualita non inferiore, zero critici, latenza/turni senza
  regressione, minimo 10 coppie. Eligible non promuove: gate operator.
- Rollback: core-lite + CLI broker sempre; allocatore shadow
  disattivabile da config, nessuna dipendenza obbligatoria.

Outcome zero-pay pilota 2026-12-28 resta evidenza: PUBLIC treatment
+12% token (gate 10% non passato su quel campione), INTERNAL Atlas
inutile su Git semplice -> bypass/deterministic sono la correzione.
