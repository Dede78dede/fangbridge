# FangBridge Roadmap — V6.5 → V8.0

## V6.5 (Current — in progress)
**Theme: RecursiveMAS Concepts (Ibrida)**

✅ Sequential Collaboration Pattern (Router→Autonomy→Gateway→Memory)
✅ SharedContext with latent state passing
✅ WorkDispatcher — unified task queue
✅ Engram integration — persistent cross-session memory
✅ Unified DB pool (9→1 fangbridge.db, WAL + mmap)
✅ Structured logging (DEBUG level, FB_LOG_LEVEL env var)
✅ Systemd timers (7 attivi: hands, health, sentinel, jules, rule-learner, vacuum, dashboard)
✅ Gemini FREE tokens operational (gemini-2.5-flash)
✅ ONNX model loaded (all-MiniLM-L6-v2, 384-dim, lazy loading)
✅ 1016 tests PASS | 0 mypy errors
⬜ Mixture Pattern (multi-expert aggregation)
⬜ Deliberation Pattern (reflector ↔ tool-caller)
⬜ Distillation Pattern (expert → learner)

## V6.6
⬜ Mypy 0 errors senza ignore-errors (refactor tipi sistemici)
⬜ Mutation score >80% (mutmut in terminale)
⬜ Benchmark regression gate operativo
⬜ Coverage >70% overall

## V7.0 — ROMA Integration (Decomposizione Ricorsiva Task)
**Inspiration: ROMA (Recursive Open Meta-Agent)**
⬜ Atomizer — decide se task è atomico o richiede pianificazione
⬜ Planner — scompone task in sotto-task
⬜ Executor — esegue task atomici (LLM, API, agent)
⬜ Aggregator — integra risultati risalendo la gerarchia
⬜ Top-down + bottom-up + left-to-right information flow
⬜ Benchmark SEAL-0 target

## V7.5 — RecursiveMAS Light (se GPU disponibile)
**Inspiration: RecursiveMAS (arXiv:2604.25917)**
⬜ Scaricare checkpoint RecursiveMAS pre-addestrati da HuggingFace
⬜ Sostituire llm_gateway con inferenza locale
⬜ Integrare OuterLink per routing semantico
⬜ 4 pattern: Sequential, Mixture, Deliberation, Distillation (già mappati in V6.5)
⬜ Velocità inferenza +1.2-2.4×

## V8.0 — GPU-Dependent Features
**RecursiveMAS full + RAO + MMoA**
⬜ Addestrare OuterLinks su domini FangBridge (code, system, memory)
⬜ Co-ottimizzazione Inner-Outer su task reali
⬜ RAO: RL per addestramento agenti ricorsivi (arXiv:2605.06639)
⬜ MMoA: gating LSTM per selezione agenti adattiva (arXiv:2605.19194)
⬜ G"odel Agent: auto-miglioramento ricorsivo (arXiv:2410.04444)
⬜ Riduzione token 34-75%

## Claw Ecosystem (Parallel Track)
| Project | Status | Target |
|---------|--------|--------|
| fangbridge-rust-bridge (0claw) | ✅ 622KB binary, 3 tools | V6.5 |
| ZeroClaw Gateway | ✅ Python, 2 tools | V6.5 |
| PicoClaw Agent | ✅ Python, 2 tools | V6.5 |
| Claw SSH (Node.js) | ⬜ da implementare | V7.0 |
| Telegram/Discord webhook | ⬜ da implementare | V7.0 |
