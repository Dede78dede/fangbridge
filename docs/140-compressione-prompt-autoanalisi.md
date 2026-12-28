# 140 — Compressione prompt-file/autoanalisi e checklist report

Data 2026-12-25. operator: correggere compressione e riprovare prompt
autoanalisi profonda. Nessun push/promozione live, pinning esclusa.

## Causa dimostrata

Prova precedente: wrapper budget comprimeva prompt-file autoanalisi
13.414 -> 2.640 caratteri (-81%) per soglia generica 12.000. La cache
Fase72 e' reversibile solo in-process/volatile: exact retrieval nel
wrapper, ma CodeWhale riceveva solo vista e handle non recuperabile.
Risultato: sezioni formali/scenari/checklist persi, cap25k superato
miss30.821, turni7, output9.274.

## Correzione

- Config `[prompt_compression]`: mode auto, prompt_file_mode never,
  autoanalysis_mode never, marker autoanalisi, cap freddo autoanalisi
  35.000 cache-miss, max output 6.000, sezioni obbligatorie esplicite.
- CLI wrapper: `--compression auto|never|reversible`,
  `--max-total-tool-calls`, `--max-output-tokens`,
  `--required-section` ripetibile, `--report-file`.
- Precedenza: override CLI > autoanalisi > prompt-file > config.
  Prompt-file generico e autoanalisi inline: originale byte-exact.
- Reversible opt-in: exact retrieval verificata; se vista perde una
  sezione obbligatoria, compressione rifiutata e originale inviato.
  Nessun fallback head/tail distruttivo.
- Enforcement wrapper a eventi/usage osservati: cache-miss cap,
  output, turni osservati, tool totali osservati; stop SIGTERM/KILL
  bounded. Overshoot possibile prima del receipt: dichiarato.
- Report checklist: sezioni mancanti o report assente = outcome
  `report_checklist_fail`, exit6. Plan espone compression preview
  chars/hash/sezioni senza lanciare CodeWhale.
- Prompt Downloads aggiornato cap35k, output conciso target <=4.500
  token, intestazioni report esatte.

## Test offline

Fase140+Fase77+Fase139: 17 unittest OK. Copertura autoanalisi file
never exact/cap35, generico file never, inline auto reversible,
rifiuto sezione persa, checklist report, enforcement ragioni.
Plan reale prompt: mode never, chars in/out uguali, sezioni OK,
Flash/low off-peak.

## Riprova CodeWhale

Da completare sotto con usage/report/dirty reali; nessun PASS dichiarato
prima dell'evidenza.

### Esito riprova 2026-12-25 18:37 CET

Wrapper Flash/low off-peak, cap35.000, max6 turni, max8 tool totali,
max output6.000, compression never, report-file checklist.

- Compressione **PASS**: prompt 13.827 -> 13.827 caratteri,
  exact_original true, sezioni prompt OK. Nessuna perdita -81%.
- Report **checklist PASS**: 208 linee/29.714 byte, tutte 10 sezioni
  obbligatorie presenti, hash registrato dal wrapper.
- Budget **FAIL output**: wrapper stop exit4 `output_tokens_cap` dopo
  receipt turno6. Usage input142.763, cache-hit121.472,
  cache-miss21.291 (entro cap35k), output15.778 (>6.000),
  reasoning4.217, turni osservati6, tool5, elapsed91,19s,
  maxrss wrapper/CodeWhale 220.848KB. Costo stimato da pricing stream
  Flash off-peak miss0,15/hit0,003/output0,60 USD per 1M:
  circa 0,0130 USD.
- Contenuto sostanzialmente completo: formalizzazione, scenari,
  tabella estensioni, A/B/C/D, limiti. Errori residui: metriche report
  sottostimate (output/costo), shortlist eseguita senza
  `--data-class public` quindi admitted[] (con public arXiv ammesso),
  capability card catalogo/partition conflati, circa 10 voci non
  elencate, alcune classi A/B/C/D imprecise, direzione classe dati
  formalizzata in modo impreciso.
- Dirty finale: modifiche Fase140 + pinning esclusa; report solo in
  Downloads, nessun duplicato repo, nessun push/promozione live.

Verdetto: **fix compressione dimostrato; autonomia profonda parziale;
budget output non rispettato**. Enforcement ha fermato dopo usage
osservato, non puo' prevenire un singolo turno/report molto lungo.
Prossimo gate: prompt/report piu' corti o max-output realistico
dichiarato da operator, non retry automatico.
