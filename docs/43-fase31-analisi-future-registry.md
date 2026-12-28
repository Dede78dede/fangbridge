# Fase 1 Future Registry — Analisi preliminare (read-only)

Data: 2026-12-21. Stato: **solo analisi**, nessuna implementazione (decisione operator).
Contesto: 4 voci della Fase 1 del `FUTURE-DEVELOPMENT-REGISTRY.txt`.

Vincoli macchina rilevanti: N4200, 3,3 GB RAM; decisione architetturale
registrata "Python stdlib-only per MCP server (zero dipendenze)".
Toolchain Rust presente: rustc/cargo **1.95.0**.

---

## 1. pulseengine/mcp — prototipo server MCP in Rust per il gateway

**Cos'è**: server MCP scritto in Rust, su stdio JSON-RPC, esposto al gateway.

**Evidenze raccolte**
- Toolchain pronta (rustc 1.95.0, cargo 1.95.0).
- Il gateway è Python; MCP su stdio è neutrale al linguaggio, quindi
  l'interoperabilità non è un problema tecnico.
- Tensione con la decisione "stdlib-only": un binario Rust compilato non ha
  dipendenze runtime e parte in millisecondi, ma introduce un secondo
  linguaggio e una pipeline di build nel progetto.
- Vincolo RAM: `cargo build` di una crate media può superare 1 GB; su 3,3 GB
  la build va fatta in momenti di carico basso. A runtime il binario è leggero.

**Proposta di scope minimo (se approvata)**
- Singolo server `pulseengine` che espone su stdio MCP 3-4 tool read-only:
  `gateway_health`, `gateway_metrics`, `provider_status`, `ram_usage`.
- Benchmark avvio (Rust vs attuali server Python stdio) come criterio di
  accettazione: il valore del prototipo è dimostrare se il guadagno in
  avvio/RAM giustifica il secondo toolchain.

**Verdetto**: fattibile, piccolo, misurabile. Candidata migliore come prima
voce da implementare. Costo: basso-medio. Rischio: accettazione del secondo
linguaggio nel repo (decisione da registrare).

---

## 2. ono-sendai — TUI offline-first per valutazioni

**Cos'è**: interfaccia TUI per valutazioni senza rete.

**Evidenze raccolte**
- Unico riferimento nel repo: il registro stesso (nessun codice, nessun doc).
- "Offline-first evaluation" con modelli locali collide con il fatto
  dimostrato (DECISIONS.md): i modelli Ollama locali disponibili
  (qwen2.5:0.5b, gemma3:1b, tinyllama:1.1b) sono troppo piccoli per tool
  calling e quindi inadatti a valutare CodeWhale/FangBridge.
- La suite di contratti profili (94/94) copre già la validazione offline dei
  server MCP senza bisogno di una TUI dedicata.

**Proposta**: ri-scope o rinvio.
- Opzione A (rinvio): voce esclusa finché non ci sono modelli locali
  utilizzabili (es. dopo upgrade RAM/hardware, Fase 3-4).
- Opzione B (ri-scope): ridurla a runner offline smoke-test della fast suite
  (curses stdlib, zero dipendenze) — utile solo se serve test senza rete.

**Verdetto**: bassa priorità sul hardware attuale; sovrapposizione con la
suite esistente. Raccomandato rinvio. Costo: medio. Valore: basso oggi.

---

## 3. plane-code — analisi statica del crate openfang-lead-memory

**Cos'è**: review statica del crate Rust `openfang-lead-memory`.

**Evidenze raccolte**
- Crate reale in `~/workspace/openfang-lead-memory`: v0.1.0, ~760 LOC in
  `src/` (11 file), MIT, deps: tokio, jamjet-engram 0.3, rusqlite (bundled),
  ollama-rs opzionale, serde, tracing, prometheus opzionale. Test/benches
  con criterion.
- **OpenFang è stato spento il 2026-12-21** (Fase 6 B+D): il crate appartiene
  a un sottosistema archiviato. Il suo valore residuo è di riferimento per il
  design di `engram_layer` (jamjet-engram) in vista di AgenticMemory/RainEngine.

**Proposta**: eseguirla come review read-only mirata (cargo clippy + lettura
di `engram_layer.rs` e `provider.rs`) solo se AgenticMemory intende riusare
il layer jamjet-engram. Altrimenti declassare a "archivio, non analizzare".

**Verdetto**: costo basso, valore condizionato a AgenticMemory. Da fare subito
prima di AgenticMemory, non autonomamente.

---

## 4. AgenticMemory — piano di integrazione knowledge graph binario

**Cos'è**: integrazione di un knowledge graph (relazioni binarie soggetto-
predicato-oggetto) nella memoria.

**Evidenze raccolte**
- Memoria attuale: Memory v5 tiered SQLite (l0_raw → l1_atomic → l2_scenario
  → l3_profile, `core/memory_tiers.py`) con estrazione LLM via
  `llm_gateway_call` (wiring Fase 28).
- Debito noto: FTS5 non aggiornato su edit memoria; cache embedding persa al
  riavvio.
- Un KG binario non richiede un motore esterno: una tabella `edges` in SQLite
  (stdlib) + indici copre il caso d'uso. Le alternative "vere" (Oxigraph,
  SurrealDB, Neo4j) sono tutte fuori budget RAM/dipendenze.

**Proposta**: produrre solo un piano di integrazione (documento), che valuti:
- tabella `edges(subject, predicate, object, ts)` nel DB esistente;
- retrieval congiunto FTS5 + attraversamento a 1-2 hop;
- interazione con la Fase 2 (RainEngine event-sourced): decidere se il KG
  nasce dentro RainEngine o prima, per evitare doppia migrazione.

**Verdetto**: scrivere il piano solo dopo aver deciso l'ordine con RainEngine
(Fase 2). Costo del piano: basso. Costo implementazione: medio-alto.

---

## Ordine consigliato

1. **pulseengine/mcp** — prototipo piccolo e misurabile, toolchain pronta.
2. **AgenticMemory (solo piano)** — decisione di design con RainEngine.
3. **plane-code** — review del crate, subito prima di AgenticMemory.
4. **ono-sendai** — rinviata a hardware/modelli migliori.

## Decisioni necessarie prima di implementare

- D1: ok a introdurre Rust come secondo linguaggio nel repo FangBridge
  (per pulseengine)? Alternative: lasciarlo in `~/workspace` separato.
- D2: AgenticMemory prima o dentro RainEngine (Fase 2)?
- D3: ono-sendai rinviata o ri-scopata a smoke-test runner?
