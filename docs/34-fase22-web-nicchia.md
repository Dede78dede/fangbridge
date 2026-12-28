# Fase 22 — Categorie C web/dati + E nicchia e trigger meta-router

Data: 2026-12-21. Nessun push.

## Test tool reali
Env senza segreti, nessun invio reale. C: geocoding endpoint pubblico OpenStreetMap query Roma PASS 1.42s; it-en-dict PASS. E promossi dopo tool reali read-only/sandbox: context-offloader, enhancements, evo, mcp-generator, ollama-functions, optimizer, ponytail (sandbox), prompt-opt, prompt-pruner, skill-connector, stitch, tokenflux, zero-cost, stitch_governance.

Non promossi e registrati in `docs/REGISTRO-SCARTI.md`: fangbridge-roma (solo fallback senza provider verificato), fangbridge-hcm (timeout 35s), fangbridge-mcp-base (ping senza valore), fangbridge-mixture (31.96s fallback bassa confidenza), fangbridge-ollama-stream (timeout 35s).

## Configurazioni reali
Backup `~/backups-fangbridge/fase22-20261221-184211/`.
- Profilo web: 7 server, aggiunti geocoding e it-en-dict.
- Nuovo profilo nicchia: 14 server E promossi.
- Profilo sperimentale: 71 → 50 dopo rimozione C/E decisi.
- Catalogo aggiornato active/profilo/esito tool reale per promossi; fail registrati per non promossi.
- Contratto web+nicchia: 20/21 pass; fail playwright timeout 25s preesistente nel profilo web, promossi C/E 16/16 pass. Doctor CodeWhale pulito.

## Trigger meta-router A-E
Implementata `TRIGGER_MAP` in `fang_propose` e documento `docs/TRIGGER-META-ROUTER.md`:
- mappa contesto/intento → categoria/profilo/sequenza per A/B/C/D/E promossi e potenziali;
- confidenza con soglia anti-rumore 0.55, alternative top-3, fallback diag+epistemic;
- potenziali solo segnalati status=potential, mai promossi implicitamente;
- D sempre approval_required=true, read-only-first, gate L1;
- F/G mai proposti, registro scarti invariato;
- metriche proposte JSONL con categoria/confidenza/outcome=proposed; accettazione/esito in proactive-outcomes.jsonl;
- skill fangbridge-subagents aggiornata per agenti/sub.

Test payload trigger 10/10 coerenti: geocoding C/web, traduzione C/web, contesto lungo E/nicchia, costo zero E/nicchia, PII E/nicchia, ssh D/privilegiato con approvazione, diagnosi A/coding, memoria B/memoria, generico fallback, roma C potential segnalato.

## Residuo
Sperimentale 50 server: A/B non ancora promossi, D non promossi, F duplicati e altri potenziali da revisione finale.
