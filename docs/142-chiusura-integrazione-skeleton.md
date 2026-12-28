# 142 — Chiusura integrazione: skeleton deterministico, prompt v2, definition of done

Data 2026-12-25. operator: continua, capire come chiudere fase
integrazione, altre idee ottenere goal autonomia lazy/RAM/self-model
senza loop token. Nessun push/promozione live senza operator, pinning
esclusa.

## Diagnosi chiusura

Il goal non e' "CodeWhale riscrive tutto": e' uso affidabile entro
hardware/token. Fatti, tabelle, metriche e checklist devono essere
deterministici; LLM deve fornire solo giudizi, scelte e falsificazioni.
Prova Pro Fase141: miss simile Flash, output/costo maggiori, tabella
manuale incompleta. Quindi chiudere spostando lavoro da LLM a codice.

## Definition of done misurabile

Integrazione chiusa shadow quando, in una sessione reale operator o
wrapper Flash/low off-peak:

1. self-model live coerente HEAD/core-lite/catalogo/partizione;
2. discover/shortlist admitted-first max3 con data-class esplicita;
3. executor allowlist one-shot con RAM reservation/release e outcome;
4. shadow/blocked mai dispatch live, SECRET mai web, MCP restart dichiarato;
5. report completo 10 sezioni + tabella A-D completa senza enumerazione LLM;
6. output LLM <=12k, miss <=35k, turni <=6, tool totali <=8, costo dichiarato wrapper;
7. dirty finale solo pinning, nessun segreto, nessun retry outcome_unknown;
8. outcome registrato privacy-safe per A/B futuro.

Non richiesti per chiusura shadow: attach MCP mid-session, provider
registrazioni operator, DB merge reale, DiffCI/Serena/Kokoro, OOM killer
coordinamento, CI remota post-push. Sono gate separati/nice-to-have,
non blocker integrazione lazy/RAM/self-model.

## Implementazione Fase142

- `report_skeleton()` in `lazy_integration.py`: sezioni obbligatorie,
  fatti live, regole/limiti, formalizzazione admission/invarianti,
  tabella A-D generata completa, scenari base, metriche wrapper.
- LLM compila solo 8 giudizi JSON brevi con limiti parole
  (totale max 990 parole); placeholder mancanti = validazione FAIL.
- CLI `fang-lazy-select skeleton [--judgments-file J]` e
  `validate-report --report-file R` exit6 se incompleto.
- Prompt v2 corto in Downloads: genera skeleton, 2 batch verifiche,
  scrive giudizi JSON, merge deterministico, valida, chat finale breve.
  Niente tabella manuale, niente metriche auto-dichiarate.
- Catalogo/component-state/cohesion aggiornati docs80-142.

## Idee alternative valutate

- Prompt compatto v2: adottato, riduce input/output e omissioni.
- Report skeleton generato: adottato, fatti non LLM.
- Capability card generated: gia' presente, fonte skeleton/partition.
- Executor live controllato opt-in: prossimo gate dopo outcome reali,
  non promozione automatica.
- Hook shortlist: gia' shadow, mantenere max3/~700 char.
- Outcome/A-B Flash vs Pro: Flash default autoanalisi; Pro execute/critical.
- Sessione operator reale: prova finale umana, non sostituita da wrapper.
- Push/CI: chiude distribuzione, non autonomia; solo conferma operator.
- Provider/DB/OOM/attach MCP: gate separati, non loop integrazione.

## Roadmap chiusura/gate/rollback

1. Fase142 skeleton+prompt v2+prova Flash: chiude integrazione shadow.
2. Uso reale operator 1 sessione: registra outcome, corregge solo bug dimostrati.
3. Push 24 commit circa + CI remota: gate operator.
4. Executor opt-in live controllato: solo >=25 outcome/variante, zero critici,
   beneficio token/RAM dimostrato, gate operator.
5. Provider/DB/OOM/attach MCP: fasi separate con evidenza specifica.

Rollback: revert commit Fase142; skeleton/prompt v2 rimossi, selector/
executor/RAM precedenti restano. Nessun dato reale migrato.

## Test/prova

- Unittest Fase142+141+140+139+137+136: **30 OK** dopo fix test RAM
  deterministico con snapshot iniettato (available reale 1476MB rendeva
  cap861MB: deny xheavy1000 corretto anche con gate).
- Stale report: fingerprint corpo senza metriche wrapper; report
  invariato pre/post run = FAIL, test dedicato.
- Prima prova Flash prompt v2: report vecchio riusato, checklist
  falso PASS; output2281/miss23536/costo0,005066, turni5. Fix stale+
  path unico+comandi esatti.
- Seconda prova: provider stream dropped dopo 2 tool, report assente,
  miss7035/output566/costo0,001471; outcome_unknown, nessun retry loop.
- Terza prova controllata diagnostica compatta su file: report
  skeleton generato e validate-report PASS, tabella76, sezioni10,
  placeholder0; miss27581 entro35k, output2427 entro6k, tool6,
  costo0,00586 USD, elapsed34,11s. **Turni7 >6**: wrapper stop
  max_turns dopo report completo, per 2 esplorazioni codice extra.
  Prompt rafforzato: non ispezionare codice/grep/read.
- Confronto output: Flash Fase140 15778, Pro141 20329, skeleton142
  2427 (-85% vs Flash140, -88% vs Pro141); costo 0,00586 vs
  0,0130/0,0568. Completezza tabella/sezioni deterministica PASS.

Verdetto chiusura: integrazione shadow chiusa dimostrata su
self-model/discover/executor/RAM/report; efficienza turni non ancora
DoD pieno. Prossima prova e' sessione operator reale o Flash prompt
anti-esplorazione, senza altro loop token automatico.
