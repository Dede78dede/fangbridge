# 0014 — RAG Kaprekar FTS5+simboli, vettori solo se battono baseline

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 (Fase 45), approvata da operator

## Contesto

Fase 45 chiedeva RAG simbolico sul corpus Kaprekar con manifest,
chunk teorema/formula, baseline FTS5+simboli, `sqlite-vec` solo se
batte la baseline ed e' leggero, gate recall@5 >= 80%, citazioni e
stato epistemico sempre, indice read-only, profilo matematica
opt-in con trigger. Su local-host: corpus reale `~/kaprekar1` (archivio
strutturato F4.6 con status/proof_status/source_ids + docs),
`sqlite-vec` assente, ONNX runtime assente nel python di sistema,
RAM 3,4 GiB con swap pieno durante la fase.

## Decisione

Baseline stdlib in `src/fangbridge/utils/kaprekar_rag.py`: manifest
con hash SHA256 per file e aggregato (inclusioni/esclusioni motivate:
fuori `docs/history/` superati e `docs/conversazioni/` derivate da
chat non etichettate), chunk per entry archivio e per heading
Markdown, indice FTS5 in memoria (corpus mai scritto, query
`query_only`), simboli (ID, costanti, formule, acronimi), stemming
leggero italiano, rerank con BM25 normalizzato + boost dichiarati.
Retrieval soltanto, nessuna generazione: ogni risultato porta
citazione e status/proof_status; Markdown non classificato resta
`unclassified_document_text`, mai promosso per inferenza.
Server MCP `fangbridge-kaprekar-rag` (3 tool) attivo nel profilo
matematica opt-in, trigger specifico retrieval prima del generico
Kaprekar. Vettori non adottati.

## Conseguenze

Gate superato su 30 query authored-by-agent dichiarate:
recall@5 0,9667 (29/30) sia FTS5 plain sia FTS5+simboli, miss
diversi (q08 plain, q20 simboli). Il valore dei simboli e' su query
esatte ID/costante e nella citazione, non un guadagno recall
dimostrato su questo set: dichiarato, non gonfiato. Dataset non
reale: query reali di operator/shadow restano la verifica piena.
Riattivazione vettori solo con: estensione/modello leggeri misurati
su local-host, stesso dataset+gate, recall strettamente migliore della
baseline a parita' di citazioni/stato. Rollback: rimozione server
dal profilo matematica + revert commit; corpus intatto per design.

## Conferma / riapertura

Conferma: gate recall@5 superato su corpus reale (docs/65), query
reali operator/shadow come verifica piena residua. Riapertura vettori
solo alle condizioni sopra; riapertura corpus escluso solo con
etichettatura epistemica per chunk.
