# 207 Outcome 10 coppie zero-pay allocatore (2026-12-28)

operator fase2: 10 coppie restanti dataset203 (5 INTERNAL deterministiche
locali, 5 PUBLIC Inferway free stesso modello/cap700/temperatura0),
treatment allocatore corsie+evidence/skeleton o Atlas/RAM manager.
Zero pay, INTERNAL mai free/web, nessuna promozione automatica.
Primo tentativo PUBLIC cap900 reasoning: control vuoti, dichiarato
invalido; ripetuto con `enable_thinking=false` entrambi i bracci.
Voti professionali Muse su evidenze attese/correttezza, critico separato;
gate finale operator resta.

| Coppia | Classe | Qualita C/T | Token prompt C/T | Output C/T | Latenza ms C/T | Turni C/T |
|---|---|---:|---:|---:|---:|---:|
| pair-02 catalogo | internal | 0 / 1 | 0/0 | 25/55 | 3/2018 | 3/2 |
| pair-03 cohesion | internal | 1 / 1 | 0/0 | 14/33 | 436/938 | 1/2 |
| pair-04 test | internal | .75/.75 | 0/0 | 84/80 | 596/1473 | 2/2 |
| pair-05 docs | internal | .5/.75 | 0/0 | 143/64 | 14/1519 | 2/2 |
| pair-06 RAM | internal | .75/1 | 0/0 | 117/212 | 25/1089 | 3/3 |
| pair-07 MCP | public | .5/1 | 47/137 | 613/279 | 27117/27747 | 1/1 |
| pair-09 provider | public | 0/.75 | 52/163 | 700/330 | 16883/30720 | 1/1 |
| pair-10 paper | public | .75/.75 | 49/123 | 700/267 | 18836/8826 | 1/1 |
| pair-11 licenza | public | .75/.75 | 47/120 | 700/259 | 69396/14251 | 1/1 |
| pair-12 TTS | public | .75/.75 | 50/133 | 700/274 | 15550/14242 | 1/1 |

Critici: 0 entrambi. Qualita media control .575, treatment .850.
Usage PUBLIC totale 5.743 token free. Ledger outcome-ab experiment
`lane-allocator-zero-pay-fase207`: registrate 24 righe (10 coppie +
pilota pair-01/pair-08 con voti gia presentati), verifier
claude-professional, solo metadati/hash.

## Gate fase206 (beneficio cache-miss >=10%, nessuna regressione)

- 10 coppie: eligible=false. Beneficio mediano cache-miss -125,5%
  (evidence aumenta prompt PUBLIC), qualita diff mediano +.125,
  latenza regressione mediana +98,6%, turni diff 0, critici0.
- 12 coppie con pilota: eligible=false, beneficio -101,6%.
- Cella PUBLIC5: qualita/latenza/turni/critici OK, min_pairs e
  cache-miss FAIL; ma beneficio token totali prompt+output mediano
  +45,7% (skeleton 180 parole taglia completion 613-700 -> 259-330).
- Cella INTERNAL5: qualita diff mediano +.25, beneficio turni 0,
  latenza mediana +4206% per startup Atlas/lane su task deterministici
  gia diretti: regressione reale, non promuovere corsia interna generica.

## Lettura professionale

Allocatore utile dove evidence+skeleton evita risposta lunga/errata
PUBLIC e dove Atlas/RAM danno fatti tipizzati complessi. Dannoso come
passaggio obbligatorio INTERNAL semplice: bypass deterministico diretto
vince latenza. Gate cache-miss da solo misura male free-pool, dove quota
consuma prompt+output: proposta operator, non applicata, gate per cella
PUBLIC su token totali >=10% con qualita/latenza/turni/critici invariati,
altre 5 coppie PUBLIC prima eleggibilita; INTERNAL solo discovery/RAM/
docs complessi, bypass cohesion/git/catalogo semplice quando comando
diretto noto. Nessuna promozione ora, rollback core-lite+CLI invariato.
Push commit fase206+207 recap/gate operator, pinning esclusa.
