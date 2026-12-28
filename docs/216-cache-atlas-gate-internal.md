# 216 — Cache Atlas disco fingerprint/mtime + re-run gate INTERNAL

Data 2026-12-28. Scelta operator opzione (a) doc215: cache Atlas su disco
fingerprint/mtime build <50ms, re-run gate cella
`internal_complex_discovery` zero-pay. Nessuna promozione automatica.

## Implementazione

- `load_or_build_atlas` in `capability_atlas.py`: cache slim di ricerca
  fuori repo `~/.local/state/fangbridge/capability-atlas/
  atlas-search-cache.json`, dir700/file600, scrittura atomica,
  `FANGBRIDGE_ATLAS_CACHE=off` disabilita, `--no-cache` CLI.
- Fingerprint mtime/size (contratto dichiarato, non hash contenuto):
  config catalogo/componenti/atlas/free-pool/budget/passport, candidati
  MCP locali+esempi e profili, dir+SKILL.md skill roots (add/remove
  cambia mtime padre), ledger outcome, moduli che costruiscono card,
  data (freshness passport/decay). 639 sorgenti su local-host.
- Validazione hit: stat lista salvata in payload, niente walk
  ricorsivo; payload compatto card-array + hay/id ricerca precomputati.
- Uso: broker `search/list/index/status`, hook Atlas, compact index,
  cell_eval. `show/plan/activate/use/deactivate` ricostruiscono Atlas
  completo fresco: correttezza azioni occasionali > latenza.
- Corrupt/miss: rebuild completo e riscrittura; meta dichiara
  hit/miss/corrupt/disabled, fingerprint, sorgenti, tempi.

## Misure su local-host (610 card, 289 skill)

| Percorso | Tempo |
|---|---:|
| Build completo miss | ~0,78-0,98s |
| Cache hit load (fingerprint+decode) | **~29-35ms <50ms** |
| Search slim precomputata | ~2,3ms/query |
| CLI `fang-capability search` warm | ~0,44s (import interprete/moduli domina, dichiarato) |

## Re-run gate 10 coppie zero-pay (fase216d, ledger unico)

Stesso dataset/rubric/metrica doc215, treatment cache hit load
sessione ammortizzato sulle 10 query, ordine AB/BA, INTERNAL mai
free/web, registrate outcome-ab+ledger unico 20 righe, gate riprodotto
da `fang-ledger gate --experiment lane-allocator-zero-pay-fase216d
--cell internal_complex_discovery`:

- Beneficio token mediano **+80,9%** PASS (≥10%).
- Qualità diff mediano 0 PASS; turni 0 PASS; critici 0 PASS; 10/10.
- Latenza regressione mediana **+32,9% FAIL** (treatment ~5,4ms vs
  control ~4,0ms/query ammortizzato; assoluto +~1,4ms/query).
- **eligible=false, promoted=false.** Gate non fudgiato: cache chiude
  il problema build (72ms→~3,3ms ammortizzati) ma search+load restano
  sopra scan catalogo grezzo in relativo.

Iterazioni dichiarate: fase216 (+92% latenza, search non precomputata),
fase216b (+25%), run miss registrato fase216c (build in gate, scartato
come evidenza), fase216d finale hit. Dedup ledger unico corretto:
source_id include experiment.

## Lettura e scelta importante operator

Valore token/contesto dimostrato, latenza assoluta trascurabile in un
turno LLM, ma regola nessuna regressione relativa non passata.
Opzioni: (1) promuovere cella per decisione operator accettando
+1,4ms/query contro -81% token contesto; (2) restare shadow e
ottimizzare search indice invertito/SQLite; (3) meta-router residente
(schema/RAM nel gate, scelta strutturale). Raccomandazione Muse:
(1) solo per discovery complessa occasionale, bypass semplice invariato,
rollback config promoted=false; altrimenti (2) senza urgenza.
Rollback cache: `FANGBRIDGE_ATLAS_CACHE=off` o `--no-cache`; core-lite
e CLI broker invariati.
