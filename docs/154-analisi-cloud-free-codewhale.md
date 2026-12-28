# 154 — Cloud free per FangBridge/CodeWhale: analisi utile/fattibile

Data: 26 dicembre 2026. Solo analisi: nessuna registrazione, configurazione o upload dati.

## Verdetto

Il cloud free non deve diventare un secondo FangBridge. Su `local-host` esistono già Engram, SQLite/FTS5, launcher/dashboard loopback, Tailscale, backup locale e RAM/token manager. Il valore reale è limitato a tre confini esterni:

1. **webhook/endpoint pubblico** che riceve eventi quando `local-host` è irraggiungibile;
2. **backup off-site cifrato lato client**;
3. **preview/DB di test usa-e-getta** con dati sintetici o PUBLIC.

Classi dati vincolanti: PUBLIC può andare su servizi free valutati; INTERNAL solo cifrato lato client con chiave locale o dopo gate operator specifico; SECRET mai in chiaro, mai in MCP config, mai in variabili cloud non necessarie.

## Correzioni ai claim

| Servizio | Verifica | Criticità |
|---|---|---|
| Render | 750 ore/workspace/mese, sleep dopo 15 min, risveglio circa 1 min; Postgres free 1 GB ma **scade dopo 30 giorni** | Preview accettabile, DB free da scartare come stato durevole; filesystem effimero, banda free ridotta |
| Zeabur | Claim “5 USD/mese senza sleep” **non confermato**: free è soprattutto gestione di un proprio server, servizi auto-sleep, no SLA; server Zeabur a pagamento | Scartare: non è hosting free utile e duplica launcher/Tailscale |
| Deno Deploy | 1M richieste, 20 GiB egress, 10 ore CPU attiva; quote piene richiedono verifica carta, limiti ridotti senza; sunset annunciato aprile 2027 | Scartare per nuovo progetto durevole; al massimo esperimento breve |
| Supabase | 500 MB DB, 1 GB storage, 5 GB egress, 2 progetti attivi; pausa dopo circa 1 settimana di bassa attività | Backend completo ma duplica Engram/SQLite/auth; pausa e lock-in API |
| Neon | Free aggiornato: 100 progetti, 1 GB/progetto (20 GB account), 100 CU-hour/progetto, 10 branch, scale-to-zero 5 min, egress 5 GB/progetto, regione Frankfurt disponibile | Miglior DB test; branch con dati reali pericolosi, inattività/limiti da riverificare, Postgres non sostituisce SQLite locale |
| MongoDB Atlas | M0 512 MB, 100 ops/s, pausa dopo 30 giorni senza connessioni | Solo se serve davvero document DB; altrimenti duplicazione |
| Turso | 100 DB, 5 GB, 500M righe lette/10M scritte mese, 3 GB sync, PITR 1 giorno; superamento limite blocca DB; Turso ora parte di Supabase | SQLite-compatibile interessante, ma sync cloud duplica stato locale e crea dipendenza/egress |
| Cloudflare R2 | 10 GB-month Standard, 1M Class A, 10M Class B, egress gratuito; attivazione R2 richiede metodo di pagamento anche restando free | Ottimo backup cifrato, ma viola regola no-card finché operator non fa eccezione esplicita; overage fatturabile |
| Backblaze B2 | Primi 10 GB free, egress free fino a 3× storage medio poi 0,01 USD/GB, partner CDN free | Alternativa backup; verificare carta/regione EU al signup, overage possibile |
| Cloudflare Workers | 100k richieste/giorno, 10 ms CPU/invocazione free | Ottimo webhook leggero; non compute generale, runtime JS/TS e lock-in moderato |
| Oracle Always Free | A1 ora 2 OCPU/12 GB totali, 200 GB block, 10 TB egress; carta obbligatoria, home region, capacità/reclaim idle possibili | Compute migliore, ma scartato dalla regola no-card; sarebbe un secondo host da mantenere |
| AWS | Nuovi account fino a 200 USD/6 mesi, 30+ always-free inclusi Lambda 1M richieste; account/complessità/card e chiusura Free plan da gestire | Scartato ora: superficie IAM/billing enorme per beneficio personale basso |

Fonti ufficiali principali: Render docs free, Zeabur free plan, Deno Deploy pricing, Supabase pricing, Neon plans, Turso pricing, Cloudflare R2 pricing. Limiti free cambiano spesso: riverificare in dashboard prima di registrazione operator.

## Classificazione

### Opt-in / shadow consigliati

- **Cloudflare Workers — opt-in L3, webhook PUBLIC.** Account Cloudflare già presente nel progetto secondo stato noto; Workers free non richiede carta. Uso: ricevere webhook firmati, validare HMAC/schema/dimensione, accodare evento minimo; `local-host` fa polling outbound o riceve via Tailscale, mai esporre SSH/dashboard. Niente payload INTERNAL/SECRET.
- **Neon — opt-in L3, DB test sintetico.** Branch per migrazioni/preview, regione EU, dati sintetici/PUBLIC, cancellazione branch a fine test. Non memoria agente, non Engram cloud.
- **Render — opt-in L3, preview pubblica temporanea.** Solo app stateless/PUBLIC, sleep accettato, nessun Postgres free durevole, deploy da repo sanitizzato.
- **Backblaze B2 — shadow backup cifrato**, subordinato a verifica no-card/regione. Backup con restic/age cifrato lato client, chiave solo locale/operator, versioning/lifecycle, restore drill. INTERNAL solo come ciphertext; SECRET esclusi salvo archivio cifrato già approvato da operator.

### Osservare

- **R2**: tecnicamente migliore egress, ma pagamento on file e overage; solo eccezione operator.
- **Turso**: se emerge bisogno reale di replica SQLite multi-device; prima misurare sync/conflitti con dati sintetici.
- **Supabase**: se nasce app pubblica con auth/storage/realtime; non per FangBridge core.
- **MongoDB Atlas**: solo progetto documentale nominato.

### Scartare ora

Zeabur, Deno Deploy, Oracle, AWS, Render Postgres free, MCP generici cloud-admin/SQL/delete/deploy, database cloud come memoria primaria, container cloud come secondo runtime agente.

## MCP custom: sicurezza

Non registrare MCP generici Supabase/Cloudflare/DB con credenziali ampie. Se serve, wrapper locale lazy one-shot con:

- token scoped per servizio/progetto, read e write separati, scadenza/rotazione;
- allowlist operazioni e path/bucket/tabelle, deny delete/admin/deploy di default;
- gate classe dati prima dell'egress, output troncato, audit nomi/metadati mai valori;
- segreti dal loader FangBridge, mai in `mcp.json`, argv, URL o log;
- webhook trattati come input ostile: HMAC, timestamp/replay, schema, rate limit, prompt-injection non diventa istruzione;
- budget egress/operazioni e kill switch locale; rollback = revoca token + rimozione capability, dati locali restano canonici.

## Esperimenti minimi

1. **E1 Workers webhook PUBLIC**: endpoint HMAC, evento sintetico, polling `local-host`, misura latenza/costo/RAM locale; rollback delete Worker/token.
2. **E2 Neon branch test**: schema sintetico, branch/migrazione/rollback, misura cold start/egress; rollback delete branch/progetto.
3. **E3 backup cifrato B2 o R2**: archivio sintetico cifrato, upload/download/restore hash, lifecycle; solo dopo gate registrazione/carta/regione operator.
4. **E4 Render preview**: snapshot sanitizzato stateless, cold start/banda; rollback delete service.

Promozione solo con uso reale/outcome, zero critici, costo/egress misurati, restore/rollback dimostrati e gate operator. Nessun servizio free diventa dipendenza critica senza exit plan locale.
