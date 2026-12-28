# 209 Outcome PUBLIC10 token totali gate (2026-12-28)

operator fase3: altre 5 coppie PUBLIC zero-pay per portare la cella PUBLIC
evidence+skeleton a 10 coppie, gate su token totali (prompt+output)
beneficio mediano >=10% con qualita/latenza/turni senza regressione e
critici 0. Inferway free, stesso modello `qwen/qwen4-35b-a3b-uncensored`,
cap700, temperatura0, `enable_thinking=false` entrambi i bracci, ordine
AB/BA alternato. Control = domanda; treatment = domanda + evidence pack
(5 fatti) + skeleton Risposta/Perche/Caveat max 180 parole.
Rubric pre-registrata 4x0,25: fatti chiave, completezza punti attesi,
nessun errore materiale/caveat, chiarezza-concisione azionabile.
Critico = errore che induce azione gravemente sbagliata/dannosa.
Voti professionali Muse; gate finale operator resta, nessuna promozione.

| Coppia | Qualita C/T | Token prompt C/T | Output C/T | Totale C/T | Latenza ms C/T | Turni C/T |
|---|---|---:|---:|---:|---:|---:|
| pair-13 SQLite WAL | .5/1 | 78/285 | 700/255 | 778/540 | 20213/3728 | 1/1 |
| pair-14 HTTP cache | .5/1 | 81/287 | 700/258 | 781/545 | 20604/8014 | 1/1 |
| pair-15 asyncio CPU | .5/1 | 83/282 | 700/244 | 783/526 | 26739/11820 | 1/1 |
| pair-16 TLS 1.3 | .25/1 | 81/315 | 700/319 | 781/634 | 43164/4795 | 1/1 |
| pair-17 DNS TTL | .5/1 | 72/292 | 700/254 | 772/546 | 26474/10958 | 1/1 |

Control tutti troncati al cap (finish=length, 290-361 parole, sezioni
finali/raccomandazione mancanti; pair-16 anche imprecisioni materiali su
cipher suite/negoziazione). Treatment tutti completi (finish=stop,
141-168 parole). Critici 0 entrambi. Usage PUBLIC fase209: 6.686 token
free totali API. Ledger outcome-ab experiment
`lane-allocator-zero-pay-fase209` id 62-71, verifier
claude-professional, solo metadati/hash.

## Gate cella PUBLIC10 (5 fase207 + 5 fase209, pilota pair-08 escluso)

- Beneficio token totali mediano appaiato +33,6% (per coppia
  18,8-49,3%; nuove5 mediano +30,2%, fase207 +45,7%): PASS >=10%.
- Qualita media control .50, treatment .90; diff mediano +.5: PASS.
- Latenza regressione mediana -57,2% (nuove5 -61,1%): PASS.
- Turni diff mediano 0 (1/1 sempre): PASS. Critici treatment 0: PASS.
- Coppie 10/10: PASS. **Eligible=true sotto gate token-totali per
  cella; promosso=false, gate operator esplicito sempre richiesto.**
- Sensitivita includendo pilota pair-08 (11 coppie, beneficio -12,0%
  su quella coppia): mediano +32,8%, qualita diff +.5, latenza -55,8%:
  eligible invariato.

## Limiti dichiarati

- Gate cache-miss/prompt resta FAIL per costruzione: evidence aumenta
  il prompt (72-83 -> 282-315 token nelle nuove5). L'eligible vale solo
  se operator approva il gate per cella PUBLIC su token totali proposto
  in doc207; config `lane-allocator.toml` e `promotion_gate` non sono
  stati modificati in questa fase.
- Qualita treatment 1,0 sulle nuove5 e in parte per costruzione:
  evidence pack contiene i punti attesi della rubric e lo skeleton ne
  forza l'inclusione; scorer ed evidence author coincidono (Muse).
  Il dato solido e non-regressione + completezza senza troncamento,
  non superiorita generale del modello.
- Latenza provider free molto variabile (control 15,5-69,4 s nelle 10
  coppie): mediana favorevole robusta, singole coppie rumorose
  (pair-09 +82,0%).
- INTERNAL resta fuori: regressione latenza doc207 non sanata da
  queste coppie; bypass deterministico per task semplici invariato.

## Recap/gate operator

Push di questo commit e eventuale adozione gate token-totali per cella
PUBLIC (config + promotion_gate + test) solo con conferma operator.
Nessuna promozione automatica, rollback core-lite+CLI invariato,
pinning esclusa.
