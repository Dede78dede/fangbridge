# Architettura FangBridge

Aggiornata 21 dicembre 2026 (Fasi 0–4 completate). Dettagli operativi nei
report di fase `docs/11–14` e in `docs/matrice-negazione-l0-l4.md`.

## Componenti

```
operator ── CodeWhale TUI (provider DeepSeek diretto, fallback OpenRouter)
            │  hook tool_call_before (L1) · guardian (L2)
            ├─ MCP core 5: Engram · codebase-memory · sys-core
            │              llm-gateway · fangbridge-meta-router
            ├─ MCP profili opt-in (coding/memoria/web/telefono/privilegiato)
            └─ sotto-agenti con toolset ridotto (L4)
Canale remoto ── policy.toml default-deny (L3) ── audit JSONL unico L1/L3
Servizi user ── tui-bridge 4203 · websocket 4204 · batch · idle
                engram 7437 · ollama sistema 11434 (OpenFang spento Fase 6 B+D, archivio consultabile)
Segreti ── ~/.config/fangbridge/secrets.env (700/600, fuori repo)
           + secret store CodeWhale · helper fang-secrets
```

## Principi

- Una sola implementazione per capacità: un gateway, un router, una memoria core.
- Core MCP minimo (5), tutto il resto catalogo/profili: avvio rapido, audit leggibile,
  superficie privilegiata solo opt-in.
- Ogni livello di negazione ha un responsabile, uno scope e un fail mode dichiarati;
  l'hook shell è guardrail anti-incidente, non confine di sicurezza.
- Stdlib-first, template MCP condiviso, schema-first dove possibile.
- Niente segreti nel repo; fonte unica fuori repo con permessi 700/600.
- Push GitHub solo su repository privati, verificati prima di ogni push.

## Non-obiettivi / rimossi

- Provider HTTP `fangbridge` su 4201: mai esistito come listener (gateway stdio);
  rimosso. Wrapper HTTP solo come sprint dedicato con test di contratto.
- Unit systemd per server MCP stdio: mismatch di modello, disabilitate.
- Routing duplicato (unified-gateway, metaorch): deprecated in catalogo.

## Fase 50: free-pool (libreria, off di default)

`src/fangbridge/free_pool/` — pool provider free quota-aware (contratti §5),
stdlib-only, non cablato a nessun server MCP (nessuna wiring nuova). Pool
`enabled=false` di default; ledger SQLite fuori repo (0600) con breaker/selezione/
sanitizzazione/outcome; tutti i provider free `public` finché la privacy non è
verificata (Fase 51). Dettagli: docs/COESIONE.md §Fase 50, config/free-pool.toml.

## Fase 51: wiring provider free-pool (chiavi per NOME, off di default)

`src/fangbridge/free_pool/` esteso: alias env `CLOUDFLARE_API_TOKEN` →
`CLOUDFLARE_API_KEY` (fonte segreti), risoluzione `{ACCOUNT_ID}` del base_url
Cloudflare, quota **Neurons** Workers AI (10.000/giorno, misurati da
`usage.neurons` quando esposti), User-Agent CLI del trasporto (Cloudflare 1010).
Context7 cablato nel profilo web **opt-in** (mai core) via `fang-mcp-run` + npx;
Groq/Cloudflare/OpenRouter restano provider free_pool `public` (ZDR non verificata,
nessuna elevazione a `internal`). Capability card minime statiche in
`config/free-pool.capabilities.json` (nessun framework). Pool `enabled=false`
invariato (attivazione = osservazione Fase 52). Dettagli: docs/70-fase51-...
e docs/COESIONE.md §Fase 51.

## Sotto-fase capability discovery (doc 86, gate PASS, nessun wiring)

`src/fangbridge/capability/` — discovery-router deterministico 3 stadi sopra
MVP FTS5 (alta recall FTS5 → rerank strutturale → assemblaggio token-budgeted
chosen/deferred/blocked). `CapabilityCard` tipizzata + validatore, registry
adapter dal catalogo esistente (93 card, 34 scarti, 96 alias, 18 privilegiati,
75 auto_enabled), policy due punti (selezione + admission gate strutturale,
immune a prompt-injection), scope a restrizione pura (`config/capability-scope.toml`).
Niente vector DB, embedding, LLM-router né schema multi-provider generico.
Eval 22 casi (docs/71): recall@10 1.0, schema p95 897, discovery p95 0.472 ms,
zero privilegiati auto → gate doc86 PASS. **Nessun wiring runtime**: il gate è
valutazione, non promozione automatica (attivazione = decisione operator / Fase 52).

## Chiusura 2026-12-22: manutenzione daily

Manutenzione FangBridge una volta al giorno 04:30, solo token gratuiti
(scripts/fang-manutenzione-daily, gate chiavi API rimosse, passi modello
solo Ollama locale o saltati). Retention programmata con manifest e
grazia 30 giorni (scripts/fang-retention). Connessioni autostart con
avviso 30s e icona desktop. Fase 49 alleggerimento PC completata.
OpenFang disabled/inactive, archivio consultabile (docs/OPENFANG-STATO.md).
Sudo NOPASSWD muse revocato a chiusura; SSH muse resta.
Dettagli: docs/MANUTENZIONE-RETENTION.md, docs/DECISIONS.md.

## Fase 52 preparazione — osservazione free-pool in delay (doc85 §3)

Report deterministico `scripts/fang-fase52-report` (sola lettura: ledger SQLite
`mode=ro`, nessuna rete/scrittura) che valuta le finestre T0+1/+3/+7/+14 con
dati chiusi ≥24 h (run del giorno escluso) sulle soglie doc85: zero paid, zero
segreti, outcome 100%, successo ≥ baseline, 429 assorbiti da breaker senza retry
in loop, Groq ≤50% quota giornaliera media, Cloudflare ≤50% Neurons/giorno medi.
Test offline 6 pass (`tests/test_fase52_report.py`, ledger sintetico).
Flag `enabled=false` invariato: il wiring manutenzione (`fang-manutenzione-daily`)
non consuma il free-pool e non esiste ledger runtime persistente cablato
(FreePool default `Ledger()` in memoria) → attivazione subordinata al gate
tecnico registrato in docs/72. Dettagli: docs/72-fase52-osservazione.md.
