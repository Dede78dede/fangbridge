# 214 — Ledger unico + passport TTL freschi (piano212 Fase3, 2026-12-28)

operator: seguire piano212, scelte importanti chiedi. Fase3 prerequisito
Fase4 celle. Nessuna promozione, zero-pay, shadow globale invariato,
cella PUBLIC promossa Fase211 invariata.

## Implementato

- `src/fangbridge/unified_ledger.py`: ledger unico append-only SQLite
  600 fuori repo (`~/.local/state/fangbridge/unified-ledger.sqlite3`,
  dir 700). Eventi outcome/provider/executor/budget/lane/passport_probe/
  embed; dedup `UNIQUE(source,kind,source_id)`; meta allowlist; mai
  prompt/risposte/output/segreti. SECRET provider/embed rifiutato,
  free/dsh_shadow solo PUBLIC.
- Import additivo read-only da outcome-ab, budget, free-pool,
  proxy-shadow, embed-ledger (mai vettori cache), lazy-executor
  dedicato, manus jsonl, lane jsonl se presente. Backup sorgenti
  700/600 con manifest SHA256 prima import (`--backup`).
- `scripts/fang-ledger import|summary|dashboard|pairs|gate|probe-passports`.
- Gate calcolabile da ledger unico: coppie per task_hash, fallback
  dichiarato sequenziale per data_class (Fase207 hash bracci diversi).
- Dashboard read-only: conteggi kind/source, esperimenti, celle
  eligible/promoted, passport fresh/stale con scadenza TTL, note
  free-pool strutturate (Inferway pack scade 2027-01-25; Baseten saldo
  UNKNOWN da console operator; Malibu breaker/non-TEE; Manus cap locale).
- Passport TTL: `refresh_local` rinnova probe_date solo passport locali
  provati ok (git/codewhale/lane-allocator/sympy), dry-run default,
  scrittura esplicita `--write`; provider evidenza cached TTL, stale
  dichiarato mai freschezza inventata. Probe registrato nel ledger.

## Evidenza live local-host 2026-12-28

- Import: 196 eventi (outcome71 budget59 executor32 embed18 provider16),
  secondo import 0 nuovi/196 skipped: idempotenza dimostrata.
  Backup `~/backups-fangbridge/unified-ledger-20261228-184242` 7 file
  700/600. Primo tentativo import fallito su timestamp ISO free-pool
  dopo outcome/budget: fix parsing ISO, sorgenti read-only intatte.
- Probe zero-pay: python/git/codewhale/lane/sympy ok, rete/provider/
  segreti 0, passport 15/15 fresh-complete, refresh locali 4/4.
- Gate da ledger unico Fase209 (5 coppie): beneficio token totali
  mediano +30,2%, qualità diff +.5, latenza -61,1%, critici0;
  eligible=false solo min_pairs10 (cella PUBLIC10 resta evidenza
  Fase207+209, promossa operator Fase211 invariata).

## Limiti / rollback

- Ledger unico è vista/import, i writer storici restano: nuovi outcome
  Fase215 scrivono outcome-ab + unico; migrazione writer completa è
  step successivo, non big-bang.
- Numeri dashboard da ledger/config, note free-pool da doc186/187/189
  con UNKNOWN dichiarati.
- Rollback: rimuovi unified-ledger.sqlite3 + script/modulo; sorgenti
  read-only intatte, core-lite/CLI broker invariati.
