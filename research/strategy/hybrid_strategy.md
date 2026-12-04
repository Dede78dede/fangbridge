# FangBridge — Analisi 3 livelli e strategia ibrida

> Generato: 2026-12-04 · Stato verificato su N4200/3.3GB, 9 core MCP connessi, zram attivo.
> Scopo: permettere all'LLM in CodeWhale di sfruttare token gratuiti e capacità FangBridge
> in modo completo, coerente e con risparmio token.

## 1. Inventario dei 3 livelli

### Livello 1 — LLM (DeepSeek, "io")
- Modello sessione: `deepseek-v4-pro` (ragionamento, ~1M contesto, cache 128 token ~90% sconto).
- Ruolo: **elaborazione logica/semantica profonda**, orchestrazione, decisioni, sintesi.
- Costo: PAGO. Va usato solo dove il valore supera il costo.

### Livello 2 — CodeWhale (harness)
- Tool nativi: `bash`, `read`, `write`, `edit`, `grep_files`, `file_search`, `list_dir`,
  `agent` (sub-agenti explore/implement/test/review/general), `todo_write`, `tool_search`,
  `execute_tools`, `present`, `create_goal`.
- MCP connector: **9 server core connessi** (meta-router, llm-gateway, Engram, sys-core,
  codebase-memory, credentials, autonomy, metaorch, claw-dbus).
- Hook (6 eventi): message_submit, tool_call_before, turn_end, on_error, subagent_spawn/complete.
- Plugin: nessuno installato (sistema presente ma inutilizzato).
- Ruolo: **esecuzione deterministica, filesystem, sub-agenti, strumenti.** Gratuito.

### Livello 3 — FangBridge
- **138 specialisti / 480 tool** (via meta-router, on-demand subprocess).
- **12 tool meta-router**: fang_call, fang_pipe, fang_debate, fang_servers, fang_orch,
  fang_auto_orchestrate, fang_recursive, fang_skills, fang_health, fang_errors,
  fang_status, fang_help.
- **20 moduli orchestratori** (via fang_orch, import in-process).
- **31 provider LLM (26 free)** via llm-gateway + **5 modelli Ollama locali** (0€):
  qwen2.5:0.5b, gemma3:1b, tinyllama:1.1b, all-minilm, nomic-embed.
- **18 categorie intent** (email, web, code, math, translate, phone, rag, security, …).
- Memoria/Engram/RAG + **276 skill** auto-attivabili.
- Ruolo: **capacità specialistiche + token gratuiti + automazione.** Gratuito o ~0€.

## 2. Matrice: chi fa cosa meglio

| Compito | Livello giusto | Perché |
|---|---|---|
| Leggere/greppare file, JSON, diff | CodeWhale nativo | 0 token, deterministico, veloce |
| Calcolo simbolico | FangBridge (sympy/qalc) | specialista, 0€ |
| Ricerca web/news | FangBridge (websearch/web-utils) | specialista, 0€ |
| Embedding/similarità | FangBridge (Ollama all-minilm/nomic) | locale, 0€ |
| Classificazione/sintesi/sommarizzazione semplici | llm-gateway free / Ollama | 0€ |
| Traduzione IT-EN veloce | FangBridge (dict + gateway) | 0€, sub-second |
| Email/Drive/Telefono | FangBridge (google/android) | unica via |
| Code graph/search | FangBridge (codebase-memory/codegraph) | specialista |
| Ragionamento profondo, architettura | ME (DeepSeek reasoning) | valore > costo |
| Verifica/consenso multi-agente | FangBridge (fang_debate, 6 free) | 0€, robustezza |
| Esecuzione codice | CodeWhale bash / FangBridge sandbox | deterministico |

## 3. Strategia ibrida — albero di routing

```
Prompt in arrivo
├─ deterministico (file/grep/json/diff/calcolo) → CodeWhale nativo (0 token)
├─ SEMPLICE (≤50 parole, classificazione/sintesi/traduzione) → llm-gateway free / Ollama (0€)
├─ MEDIO (multi-step, specialisti) → fang_call + gateway free + io solo per sintesi
└─ COMPLESSO (ragionamento, architettura, debug) → IO (ragionamento) + fang_debate per verifica
```

Regole di risparmio token:
1. **Mai usare il modello pay per ciò che Ollama/gateway free fanno gratis.**
2. **Append, non riscrivere** (cache 128 token ~90% sconto).
3. **fang_call ha cache 5 min** + semantic cache: prompt identico → risposta istantanea.
4. **Sub-agenti su flash** per esplorazione; io (pro) solo per review/decisioni.
5. **Comprimere** i prompt lunghi con tokenflux prima di chiamate costose.

## 4. Elaborazione logica vs semantica

- **Logica/deterministica** (parse, calcolo, trasformazioni, esecuzione): CodeWhale nativo +
  specialisti sympy/qalc/codegraph. Mai "pensare" ciò che si può calcolare.
- **Semantica/embedding** (similarità, retrieval, NLU leggera): Ollama embeddings + RAG + memory.
- **Semantica profonda/ragionamento** (progettazione, causalità, trade-off): ME + fang_debate.

## 5. Strategie emergenti (proposte)

1. **Self-routing pre-turn**: hook `message_submit` classifica già intent+complessità; si può
   estendere per instradare i SIMPLE direttamente a Ollama **prima** che il prompt raggiunga
   il modello pay (risparmio massimo). — richiede tua decisione (vedi domande).
2. **Meta-learning routing**: metaorch traccia le performance degli agenti → instrada al migliore.
3. **Circuit breaker + ranking provider**: gateway seleziona automaticamente il free provider sano.
4. **Verifica autonoma**: fang_debate come "second opinion" 0€ sulle mie risposte complesse.
5. **Skill auto-attivate**: detector (276 skill) già attivo; estendere a spawn parallelo mirato.

## 6. Domande chiave (da decidere insieme)

1. Vuoi che i prompt SEMPLICI vengano risolti da Ollama/gateway **senza passare da me** (modello pay)?
   (max risparmio, ma perdo visibilità su quei turni.)
2. La strategia di routing va codificata come **policy/rules eseguibile** (letta dal meta-router)
   o restano istruzioni per me?
3. Confermi che l'allowlist (policy.toml) è il solo perimetro remoto, e il resto è fidato locale?
4. Vuoi un **operation_risk_model.json** formale (F1-01) come deliverable nel repo?
