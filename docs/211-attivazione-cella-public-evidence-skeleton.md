# 211 Attivazione cella PUBLIC evidence+skeleton (2026-12-28)

operator: "Se ok attivala". Attivata/promossa solo la cella
`public_evidence_skeleton` in `config/lane-allocator.toml`:
`eligible=true`, `promoted=true`, `promoted_by="operator"`.
Evidenza Fase209/210: 10 coppie PUBLIC zero-pay, beneficio mediano
token totali +33,6%, qualita media .50->.90, latenza mediana -57,2%,
turni pari, critici 0; gate token totali >=10% senza regressioni.

Semantica runtime `classify`/`fang-lane plan`: solo task PUBLIC
instradati `free_public` con capability `math-evidence` o `free-pool`
ricevono `promotion_cell=public_evidence_skeleton`, `promoted=true`,
`execution=promoted_cell`, evidence pack budget300 e skeleton output
Risposta/Perche/Caveat max180 parole. `promotion_gate` per la cella
restituisce `promoted=true` solo se il gate sulle coppie passa e la
config e promossa.

Confini invariati: `mode="shadow"` globale, altre corsie/celle shadow,
INTERNAL locale mai free/web, SECRET blocked, task semplici bypass,
critical zero-pay non promosso/fallback pay silenzioso vietato,
meta-router occasionale invariato, provider free shadow invariati.
Rollback immediato: impostare
`promotion_cells.public_evidence_skeleton.promoted=false`
(poi core-lite+CLI broker); nessun default CodeWhale cambiato.
