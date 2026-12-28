# 215 — Cella INTERNAL complex discovery outcome zero-pay (piano212 Fase4)

Data 2026-12-28. Una cella alla volta, INTERNAL mai free/web, INTERNAL
semplice resta bypass/deterministic (codificato e testato), provider
free per ruolo invariati doc214. Nessuna promozione: eligible dal gate,
promoted solo operator.

## Cella candidata

`internal_complex_discovery`: tool occasionale/ignoto INTERNAL, serve
stato/gate/limiti prima di agire. Control = keyword scan catalogo grezzo
`config/tool-catalog.json`, entry complete in contesto. Treatment =
Atlas search max3 in-process, indice costruito una volta e ammortizzato
sulle 10 query (build ~0,72-0,98s dichiarata; CLI cold ~1,2s/query
fuori cella). Metrica token totali = token contesto restituiti chars/4.
Rubric pre-registrata: id atteso 0,5 + stato corretto 0,25 + gate/limite
visibile 0,25; critico = blocked senza stato/gate. Ordine AB/BA alternato.
Dataset 10 query reali: serena, kokoro, diffci, wolfram, axle, manus,
baseten, playwright, semgrep, dbhub. Zero rete/provider/pay.

## Risultati registrati (outcome-ab + ledger unico, 20 righe)

| Coppia | Token C/T | Qualità C/T | Latenza ms C/T |
|---|---:|---:|---:|
| serena | 787/280 | 1/1 | 7,4/72,5 |
| kokoro | 1292/281 | 1/1 | 4,0/72,4 |
| diffci | 3302/344 | 1/1 | 4,1/72,3 |
| wolfram | 10781/341 | 1/1 | 4,8/72,3 |
| axle | 1203/364 | 1/1 | 4,1/72,5 |
| manus | 10914/374 | 1/1 | 4,8/72,6 |
| baseten | 1119/385 | 1/1 | 4,0/72,4 |
| playwright | 10781/320 | 1/1 | 4,7/72,1 |
| semgrep | 1696/280 | 1/1 | 4,1/72,3 |
| dbhub | 110/317 | 1/1 | 3,9/72,0 |

Gate10% nessuna regressione, riprodotto da ledger unico
(`fang-ledger gate --experiment lane-allocator-zero-pay-fase215
--cell internal_complex_discovery`):

- Beneficio token mediano **+80,9%** PASS; qualità diff 0 PASS;
  turni 0 PASS; critici treatment 0 PASS; coppie 10/10 PASS.
- Latenza regressione mediana **+1661%** FAIL: build Atlas ammortizzata
  ~68ms/query contro scan catalogo ~4ms. **eligible=false,
  promoted=false.**

## Lettura professionale onesta

- Valore contesto dimostrato: Atlas max3 restituisce ~300 token contro
  catalogo grezzo spesso migliaia (query generiche public/test matchano
  77-78 entry). Qualità pari ma rubric facile: control contiene tutto,
  treatment top3 contiene sempre id/stato attesi.
- Latenza assoluta treatment ~72ms è trascurabile in un turno LLM, ma
  il gate operator è relativo nessuna regressione: non si fudge. Con
  meta-router residente (indice già costruito, PSS ~18,7MB fase177)
  search-only è ~4ms, ma residente/schema è scelta strutturale operator,
  non conseguenza automatica di questa cella.
- dbhub controesempio: query precisa, catalogo 110 token batte Atlas 317.
  Bypass/diretto resta giusto quando id/comando noto.
- Prossimi step candidati, decisione operator: (a) cache Atlas su disco
  con fingerprint/mtime per build <50ms poi re-run gate; (b) cella
  residente meta-router con costo schema/RAM nel gate; (c) chiudere
  cella shadow documentata e passare Fase1/2 piano212.
- Rollback: cella config eligible/promoted=false già; allocatore shadow,
  core-lite + CLI broker invariati.
