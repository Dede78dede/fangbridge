# 210 Adozione gate token totali cella PUBLIC (2026-12-28)

operator: push fase3 e adozione gate token totali PUBLIC. La metrica
`total_tokens` (prompt+output) e adottata in
`config/lane-allocator.toml` solo per la cella
`promotion_cells.public_evidence_skeleton`, sulla base Fase209:
10 coppie PUBLIC, beneficio mediano +33,6%, qualita media .50->.90,
latenza mediana -57,2%, turni pari, critici 0.

`promotion_gate(..., cell="public_evidence_skeleton")` e CLI
`fang-lane gate --cell public_evidence_skeleton --file pairs.json`
richiedono: cella abilitata, tutte le coppie `data_class=public`,
almeno 10 coppie, beneficio token totali >=10%, qualita non inferiore
oltre 0.05, latenza non peggiore oltre 10%, turni non peggiori,
critici treatment 0. Coppie INTERNAL, cella ignota o beneficio <10%
restano non eligible.

Confini invariati: `mode="shadow"`, eligible=true per la cella non
significa promosso/default; `promoted=false`, gate operator esplicito
sempre richiesto, INTERNAL bypass/locale e SECRET blocked invariati,
rollback core-lite+CLI. Gate legacy cache-miss resta default fuori
cella e resta FAIL dichiarato per evidence+skeleton perche evidence
aumenta il prompt: il beneficio dimostrato e sul totale prompt+output
e completezza senza troncamento, non superiorita generale.
