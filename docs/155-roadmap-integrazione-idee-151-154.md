# 155 — Roadmap integrazione idee doc151–154

Data: 26 dicembre 2026. Stato base: HEAD locale `2705d66`, 3 commit ahead origin `bd4a9cc`, CI ultima pushatta verde Python3.12/3.13, dirty solo pinning esclusa. `local-host` irraggiungibile SSH al momento stesura: documento workspace, commit repo doc155/cohesion da fare appena torna, nessun push/registrazione/configurazione cloud.

Principio: uso reale prima di nuove capability. Ogni fase shadow/opt-in, PUBLIC per free/cloud, INTERNAL solo locale/ciphertext approvato, SECRET mai remoto in chiaro. Promozione solo ≥25 outcome validi/variante, 0 critici, qualità non inferiore, beneficio miss/task ≥20% o equivalente misurato, gate operator. Niente enterprise, loop sintetico, daemon residenti, secondo stato agente.

## Fase 0 — Push e baseline outcome (immediata)
- Obiettivo: push 3 commit Fase149–152, CI verde, dashboard outcome azzerata come baseline.
- Dipendenze: local-host raggiungibile, status solo pinning.
- Gate operator: conferma push.
- Implementazione: commit doc155/cohesion, push privato, verifica CI 3.12/3.13, snapshot team aggiornato solo se operator lo invia di nuovo.
- Test: subset CI, cohesion/discover/leak/diff.
- Outcome: run CI, ahead0.
- Rollback: revert commit, niente force.
- Costo: token ~0, RAM trascurabile.

## Fase 1 — Uso reale guidato (2–4 settimane calendario, task veri)
- Obiettivo: raccogliere outcome reali, non sintetici, su route Pro default/Flash/free PUBLIC/executor shadow.
- Dipendenze: Fase0, checklist doc150.
- Gate operator: ogni sessione è sua; qualità0..1 record30s.
- Implementazione: nessuna nuova feature; solo fix bug emersi da uso reale, import budget→outcome automatico se attrito dimostrato.
- Test: regressione mirata per bug.
- Outcome target: ≥10 task veri etichettati prima di qualsiasi A/B nuovo; poi ≥25/variante per promozione.
- Rollback: n/a.
- Costo: solo task che operator farebbe comunque; peak DeepSeek evitato per test Muse.

## Fase 2 — ACI/Plan/Git A/B reale (doc151–152)
- Obiettivo: dimostrare beneficio ACI view/search/edit-check, Plan strutturato, Git proposal.
- Dipendenze: Fase1 in corso, capability già shadow/opt-in catalogo81.
- Gate operator: approva piani, conferma commit/push sempre manuale.
- Implementazione: nessuna estensione; usare su task veri alternando con/senza ACI, registrare token proxy/errori/accettazione Git proposal.
- Test: esistenti Fase152; nuovi solo da failure reali.
- Outcome: E1 ACI 3 task poi estendere, E2 Plan 3 sessioni, E3 Git proposal accettazione/modifiche.
- Rollback: disattivare opt-in, revert `2705d66` se dannoso.
- Costo: view100 -83% proxy sintetico da confermare reale; RAM CLI one-shot light.

## Fase 3 — Provider free shadow (doc153)
Ordine stretto, uno alla volta, registrazione sempre operator no-card/EU verificata al signup:
1. Verifica zero-costo fascia OpenRouter esistente 50 vs1.000/giorno, `data_collection: deny`, contributor evitati.
2. Inferway + Malibu (Fase91 già adapter): operator registra, chiavi file600 mai chat, smoke tool/streaming/latenza PUBLIC, Malibu mai INTERNAL/SECRET/PII.
3. freelm A/B contro free-pool esistente.
4. AI21 trial 10 USD no-card: attivare a ridosso test, PUBLIC, scadenza tracciata.
5. Baseten condizionato: solo se crediti/no-card dimostrati al signup, Model APIs mai dedicated.
- Gate operator: ogni registrazione, ogni chiave, stop se carta/auto-billing.
- Implementazione: adapter shadow esistenti/nuovi minimi, quota/usage nel budget/outcome, alias mai default/emergency.
- Test: mock+smoke PUBLIC, tool-call, streaming, 429/backoff, secret scan.
- Outcome: A/B 3 task PUBLIC contro OpenRouter free/Flash, poi ≥25/variante promozione.
- Rollback: rimuovi alias/chiave, provider resta inventory.
- Costo: free/trial, cap per run, RAM processo CLI light.
- Scarti espliciti: Alibaba Singapore carta/auto-pay, redteam cookie, SambaNova evidenza402/503, Aion/Modal carta/pagamento, ModelScope observe finché Italia/no-card/privacy non dimostrati, Scaleway observe, Venice/Upstage/Replicate trial non dimostrati.

## Fase 4 — Cloud confini esterni (doc154), solo bisogno nominato
Sequenza per valore/rischio, ogni passo gate operator registrazione:
1. Neon DB test sintetico/PUBLIC branch Frankfurt: fixture, teardown, mai stato durevole personale.
2. Cloudflare Workers webhook PUBLIC HMAC/schema, local-host polling outbound, mai esporre SSH/dashboard, rate/costo guard.
3. Backblaze B2 backup cifrato se no-card/EU verificati: restic/age client, chiave locale, restore drill, egress misurato.
4. Render preview sanitizzata opt-in: Postgres free scade30gg mai durevole, sleep accettato.
- Implementazione: wrapper lazy scoped allowlist, mai MCP SQL/admin/delete/deploy generici, segreti solo loader nominato.
- Test: sintetico, HMAC negative, restore drill, teardown verificato, egress/costo.
- Outcome: costo/egress/latenza/rollback dimostrati; INTERNAL solo ciphertext approvato.
- Rollback: delete progetto/bucket/webhook, revoca token.
- Costo: free tier, alert soglie, RAM locale one-shot.
- Osservare: R2 pagamento on file, Turso/Supabase/Mongo duplicazioni. Scartare: Zeabur claim, Deno carta/sunset, Oracle/AWS carta/secondo host.

## Fase 5 — DSH stop (doc147/149)
- Nessun ulteriore investimento: launcher più lento/RAM costo UNKNOWN, ACP bloccato credenziale.
- Riapertura solo se: usage/costo esposti in budget, A/B PUBLIC batte nativo, gate operator external-consent esplicito.
- Scarti: bridge community, plugin import senza bisogno nominato, serve ACP senza client reale, install-bundle/pnpm.

## Fase 6 — Review promozione e chiusura (controllo 4 gennaio 2027 + outcome maturi)
- Obiettivo: decidere con dati executor/meta-router/ACI/provider/cloud: promuovi opt-in live limitato, mantieni shadow, o scarta/registra.
- Dipendenze: Fasi1–4 outcome, maintenance T0+3/+7/+14, REGISTRO-SCARTI.
- Gate operator: ogni promozione/default/push/registrazione/spesa.
- Implementazione: solo promozioni approvate, catalogo/componenti/cohesion/docs aggiornati, snapshot team rigenerato sanitizzato.
- Test: CI verde, E2E, leak, wheel.
- Rollback: revert promozione, shadow ripristinato.
- Costo: review, niente token sintetici.

## Scarti espliciti complessivi
Browser Computer Use generico, sandbox Docker intero, full-duplex, cloud canvas/secondo stato, auto-commit/merge Git, alias skill ACI, layer/DI enterprise, vector residente, provider carta/auto-billing, MCP admin generici, SECRET/INTERNAL a free/cloud in chiaro.

## Priorità sintetica
Fase0 push → Fase1 uso reale → Fase2 A/B già implementato → Fase3 provider uno alla volta → Fase4 cloud solo bisogno → Fase6 review. DSH fermo.
