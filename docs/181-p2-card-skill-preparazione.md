# 181 — Preparazione P2 card/skill aggiornata (2026-12-26)

**Ambito: preparazione e piano gate, nessuna implementazione P2 in questa fase.**

## Obiettivo
Rendere Atlas/meta-router più precisi senza aumentare schema residente: card con esempi, anti-uso, failure, fallback, p95 e decay; skill con precision/conflict misurati. Aggiornato con MCP stateless 2026-07-28 (doc176), pacing MCP (doc177), P1 costo residente (doc178) e pattern gateway locali (doc180).

## Card v2 proposta (on-demand, max 3)
Campi aggiuntivi compatti, generati da fonti vive/outcome, mai testo libero backend:
- `examples`: 1 positivo breve, argv tipizzato, data-class, scope.
- `anti_use`: quando non usarla e alternativa preferita.
- `failure_modes`: timeout/outcome_unknown, quota UNKNOWN, restart MCP, blocked gate, rug-pull `blocked_rugpull`.
- `fallback`: capability/CLI canonica o spiegazione gate; mai fallback silenzioso a paid/free remoto per INTERNAL/SECRET.
- `p95`: latenza/RAM/schema/output da outcome reali; `UNKNOWN` se n insufficiente, mai inventato.
- `decay`: ultimo outcome, età evidenza, stale dopo soglia per classe (provider/quota breve, CLI locale lunga), declassamento solo proposta.
- `definition_hash`/version/digest per MCP; cambio → fail-closed doc180.
- `protocol`: MCP legacy/stateless dichiarato, discover/cache/MRTR/Tasks/Skills-over-MCP solo se dimostrato; Apps UI non promessa in TUI, OAuth plugin non assunto.
- `profile_refs`: profili dichiarativi doc180, budget RAM/schema, rollback core-lite.

Budget card: indice residente invariato; card completa target ≤300 token, esempi/failure solo su show/plan, search resta max3 compatto.

## Skill precision/conflict
- Dataset etichettato personale: prompt veri/sintetici PUBLIC/INTERNAL, skill attesa, anti-skill, conflitto noto, data-class, risk.
- Metriche: precision@1/@3, recall@3, false-positive hook, conflict rate, token caricati, turni risparmiati/aggiunti, qualità/critici.
- Caricare **una** skill; se due confliggono, mostrare diff trigger/risk e chiedere operator o usare CLI canonica.
- Skill remota/Skills-over-MCP: digest+approval+scan, mai auto-trust; bundle skill CodeWhale ≠ Skills-over-MCP dimostrato.
- Decay skill: ultimo uso/outcome, versione/hash, stale se trigger non matcha o failure ripetuti.

## Esperimenti e gate
1. **P2.0 baseline**: card attuali vs dataset 30-50 prompt, precision/recall/turni/token.
2. **P2.1 card v2 shadow**: esempi/anti-uso/failure/fallback su 12 capability frequenti; gate precision@3 non inferiore, miss/task corretto -10% o -1 turno medio, zero critici.
3. **P2.2 p95/decay**: outcome ledger reale; p95 solo n≥10, decay non promuove/declassa automaticamente.
4. **P2.3 skill conflict**: coppie conflittuali note; gate scelta corretta o escalation, mai doppia skill residente.
5. **P2.4 A/B Atlas vs meta-router**: stessi task doc177 più rug-pull/profile/quarantine; promozione solo ≥25/variante, qualità pari, beneficio, gate operator.

## Rollback
Flag/config card v1, rimozione campi v2, profilo core-lite invariato, skill registry metadata precedente. Nessun gateway residente, registrazione, spesa o push impliciti.

## Sequenza consigliata
P2.0 baseline → P2.1 card frequenti → P2.3 conflict → P2.2 p95/decay quando outcome bastano → P2.4 A/B. Prima di implementare: conferma operator su dataset e soglie.
