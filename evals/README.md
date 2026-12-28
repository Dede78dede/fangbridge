# Eval offline FangBridge (Fase 34)

Regressioni riproducibili per trigger meta-router, gate L1 e skill,
**senza chiamate LLM, senza rete, senza segreti**.

## Stato Promptfoo

Promptfoo **non è installato** su local-host e non è stato installato in questa
fase: verificato 2026-12-21, `promptfoo@0.128.0` ha unpacked size
36.522.845 byte per il solo pacchetto, con dipendenze pesanti
(express, socket.io, drizzle-orm, @libsql/client, SDK OpenAI/Anthropic,
posthog-node telemetria, OpenTelemetry) — installazione stimata centinaia
di MB e RAM di avvio incompatibile con local-host (N4200, ~1 GB RAM libera,
sessione operator attiva). Blocco registrato in `docs/REGISTRO-SCARTI.md`
e scheda `docs/esperimenti/README.md`.

Equivalente locale, stessi casi:

```bash
scripts/fang-eval                 # tutti i casi, sequenza singola
scripts/fang-eval --only gate     # router | gate | skill
scripts/fang-eval --json          # report JSON
~/venvs/fangbridge/bin/python -m pytest tests/test_fase34_eval_sandbox.py -q
```

## File

- `cases.json` — fonte unica dei casi (id, kind, input, expect).
  Semantica expect: uguaglianza, suffisso `_contains` (sottoinsieme),
  suffisso `_min` (soglia). Aggiungere un caso = aggiungere una voce qui
  e rigenerare la config Promptfoo.
- `provider.py` — provider script locale; interfaccia Promptfoo Python
  `call_api(prompt, options, context)`. Router reale
  (`fang_propose`) e gate reale (subprocess hook) girano con HOME
  temporanea e `FANGBRIDGE_SECRETS_FILE=/dev/null`: log e segreti reali
  mai toccati.
- `promptfooconfig.yaml` — config Promptfoo generata da `cases.json`
  (`scripts/fang-eval --write-promptfoo-config`, sync verificato da test).
  Provider `file://provider.py`, asserzioni javascript su output JSON.
  Quando Promptfoo sarà disponibile (fuori local-host o finestra dedicata):
  `npx promptfoo@0.128.0 eval -c evals/promptfooconfig.yaml` — prima
  riverificare dimensione/versione, mai provider LLM a pagamento per
  queste regressioni deterministiche.
- `promptfooconfig.echo.yaml` — smoke config con provider `echo`
  integrato Promptfoo (offline), per verificare l'installazione senza
  toccare i casi veri.

## Sandbox collegata

`scripts/fang-sandbox` (Bubblewrap, opt-in, fail-closed): rete off,
home invisibile, env ripulita, workspace rw esplicito. Vedi
`docs/54-fase34-promptfoo-bubblewrap.md`. Il gate L1 resta invariato e
non viene bypassato dal wrapper.

## Trigger offline Fase 44

`trigger_dataset.json` (182 casi anonimizzati dichiarati:
sintetici + eval34, split train/holdout/eval34) e
`trigger_optimizer.py` (baseline regole reale vs candidato NB
rescue stdlib, selezione CV solo train). Comando:
`scripts/fang-trigger-eval [--json]` (exit 2 = gate chiuso).
Esito Fase 44: holdout 0,8714 vs 0,8571, 1 critico D, gate non
passato, artefatto fuori runtime. Vedi docs/64.

## RAG Kaprekar Fase 45

`kaprekar_rag_queries.json` (30 query authored-by-agent dichiarate,
acceptable chunk archivio, gate recall@5 >= 0,80) e
`kaprekar_rag_manifest.json` (snapshot manifest corpus: 18 file,
253 chunk, hash aggregato). Comando: `scripts/fang-kaprekar-rag
status|manifest|search|eval` (exit 2 eval sotto gate). Esito:
FTS5+simboli 29/30 = 0,9667, FTS5 plain 29/30 miss diverso.
Vedi docs/65 e ADR 0014.

## llama.cpp micro-task Fase 46

llamacpp_microtasks.json (8 task sintetici dichiarati, gate
promozione nel file) e llamacpp_benchmark.py (stdlib, dry-run
default; --run sequenziale stessi pesi via blob GGUF Ollama,
server effimero localhost ucciso sempre, unload Ollama). Comando:
scripts/fang-llamacpp-bench [--run --gguf <blob>] (exit 2 = gate
non passato). Esito 2026-12-22: Ollama 0/8 memory-guard, llama
5/8 mediana warm 16,99 s: scarto runtime (docs/66, ADR 0015).

## pulseengine Fase 47

pulseengine_results.json: gate dichiarato prima (avvio mediano
<50 ms, RSS <15 MB, parita' 4 tool), metodo e numeri registrati su
local-host (prototipo fuori repo ~/workspace/pulseengine-prototype,
baseline Python fang_mcp_common). Esito 2026-12-22: gate superato
3,213 ms / 2,416 MB vs 85,967 ms / 12,730 MB; nessuna wiring
(docs/67, ADR 0016).
