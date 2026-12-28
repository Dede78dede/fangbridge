# 141 — Autoanalisi Pro, output realistico, metriche wrapper, tabella A-D generata

Data 2026-12-25. operator: altro giro implementazione, prova modello
DeepSeek Pro. Nessun push/promozione live, pinning esclusa.

## Contesto Fase140

Report completo/checklist PASS ma output15.778 > cap6.000, metriche
report sottostimate, shortlist senza `--data-class public`, circa 10
voci A-D omesse/classi imprecise. Cap output 6k era irrealistico per
report profondo 10 sezioni: enforcement fermava dopo receipt, non
preveniva turno lungo.

## Implementazione

- Config autoanalisi: cap cache-miss35.000, **target output8.000,
  cap output realistico12.000**, max6 turni, max8 tool totali di
  default nel piano (anche task execute Pro, prima 8 turni classe).
- Pricing config off-peak USD/1M verificati 2026-12-25: Pro
  miss0,66/hit0,022/output1,98; Flash0,15/0,003/0,60; peak x2.
  `estimate_cost_usd` stima da stream-json, UNKNOWN se modello non
  tariffato, mai inventato.
- Wrapper appende al report `## Metriche wrapper (autoritative)`
  idempotente con marker: provider/model/reasoning, turni/tool
  osservati e max, input/hit/miss/output/reasoning, cap/target,
  elapsed, stopped/reasons, compressione, costo stimato. Prevale su
  metriche auto-dichiarate dal modello. Checklist sezioni dopo append.
- `fang-lazy-select partition --format markdown`: tabella A-D
  generata completa compatta, tutte le voci catalogo una riga ciascuna,
  conteggi/somma. Prompt autoanalisi la richiede integralmente o id
  raggruppati completi, niente enumerazione manuale con omissioni.
- Shortlist executor: output dichiara `data_class` esplicita e hint
  se admitted vuoto fuori public; prompt Batch B usa
  `--data-class public` per ricerca paper arXiv.
- Prompt Downloads aggiornato Pro/low target8k/cap12k, tabella
  generata, metriche wrapper autoritative.

## Test offline

Da completare con esiti reali sotto.

## Prova CodeWhale DeepSeek Pro

Da completare con usage/report/dirty reali; nessun PASS prima evidenza.

### Esiti test offline 2026-12-25

- Unittest Fase141+140+139+137+136+77+76: **39 OK**.
- Mypy quality-venv mirato budget/lazy/executor: **Success 3 file**.
- Discover76 findings[], cohesion findings[], diff-check OK,
  leak scan 14 file hits0.
- Plan Pro/low off-peak: compression never 14.220->14.220,
  cap35k target8k/cap12k turni6/tool totali8, core-lite OK.

### Prova CodeWhale DeepSeek Pro 2026-12-25 18:46 CET

Wrapper execute Pro/low off-peak, cap35k, max6 turni, max8 tool
totali, target output8k/cap12k, compression never, full-access,
report checklist + metriche wrapper.

- **Checklist PASS**: report 219 linee/30.285 byte, 10 sezioni +
  metriche wrapper autoritative appese.
- **Budget FAIL output**: wrapper stop exit4 `output_tokens_cap`.
  Usage input84.306, cache-hit61.312, cache-miss22.994 entro cap,
  **output20.329 >12.000**, reasoning11.390, turni osservati3,
  tool4, elapsed195,58s. Costo stimato pricing config/stream
  **0,056776 USD** off-peak.
- Metriche auto-dichiarate nel report errate/sottostimate
  (output~4,6k, costo~0,006, turni/tool diversi): sezione wrapper
  autoritativa le corregge, come progettato.
- Contenuto: formalizzazione/scenari/self-model sostanziali, ma
  tabella estensioni ancora manuale con raggruppamenti/omissioni
  (~10 voci non elencate dichiarate), classi imprecise (es.
  budget-policy A invece di C generata), shortlist eseguita senza
  `--data-class public` nonostante prompt aggiornato, HEAD citato
  a0a8f7f perche' Fase141 non ancora committata durante prova.
- Confronto Flash Fase140: miss21.291/output15.778/costo~0,0130,
  report completo. Pro/low in questa prova: miss simile, output e
  costo maggiori, completezza non superiore. **Pro non dimostrato
  migliore per autoanalisi**; Flash resta scelta economica default
  per questo task, Pro per execute/critical reali.

Verdetto: implementazione metriche/tabella generata/shortlist
dimostrata offline; prova Pro **FAIL output/completezza tabella**.
Enforcement wrapper ferma a usage osservato, non previene singolo
turno/report lungo con reasoning+tool-call report. Prossimo gate
operator: prompt compatto v2/report skeleton generato o cap output
dichiarato >=24k accettando costo; nessun retry automatico.
