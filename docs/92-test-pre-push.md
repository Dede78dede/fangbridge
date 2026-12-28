# Fase test pre-push — 2026-12-24

Nessun push, DeepSeek paid escluso, pinning doc esclusa, default/live/shadow invariati.

## Evidenze
- Changed tests Fasi59-68: 62 passed (pytest 9.0.3 via PYTHONPATH python3.13 site-packages; shim pytest/mypy rotti preesistenti, ruff/bandit assenti).
- Relevant subset contract/security/config/maintenance/search-stt/coherence/mcp/router: 49 passed, 2 skipped, 2 failed iniziali Fase55.
- Fix mirati: `scripts/fang-lowram-benchmark` misura rg/fd se presenti o absent; test Fase55 environment-independent; free_router documentato in test_code_quality (catalogo locale gitignored disabled/opt-in). Retest Fase55 3 passed, orphan test 1 passed.
- Broad subset quick/critical/docs/git/code-quality/mcp/gateway/memory: 83 passed, 1 skipped, 2 failed iniziali (orphan free_router corretto; webui import pydantic_core ambiente preesistente).
- Collect suite: 2488 test, 7 errori collection preesistenti numpy/pydantic_core Python3.14 vs pacchetti 3.13.
- Contract MCP: PASS 61/61. Observability CLI ok. Proxy shadow help ok. py_compile changed ok.
- Config free-pool: enabled, maintenance_daily_only=true, paid_fallback=false.
- Secret scan diff sk-pattern 0; nessun .env/secrets/pem/key tracciato.
- Repo autenticato example-owner/fangbridge PRIVATE verificato, nessun push.
- CodeWhale doctor: route DeepSeek non verificata/saldo esaurito; install/config/sandbox ok.

## Classificazione
- Regressioni 59-68: free_router non registrato/documentato nel test orphan (corretto).
- Preesistenti ambiente: pytest/mypy shim, ruff/bandit assenti, numpy/pydantic_core collection, webui import.
- Preesistente test brittle Fase55 rg/fd assenti: corretto script+test.

## GO/NO-GO
GO condizionato push privato dopo gate operator, pinning esclusa, accettando suite completa non verde per ambiente e DeepSeek saldo esaurito. NO-GO se richiesta suite completa verde o pinning inclusa senza decisione.

## Analisi CodeWhale senza token paid (non eseguita)
Provider nativi auth store: deepseek (saldo esaurito), nvidia-nim, openrouter, zai, google. Free/public candidati: OpenRouter free 20 RPM/50 RPD, NVIDIA trial ~40 RPM public, ZAI Flash free ma rate-limit osservato, Gemini free quota; Groq/Cloudflare/Cohere via free-pool/MCP non nativi CodeWhale.
Contesto: config context thresholds alti ma budget operativo prudenziale input 25-30k, schema core-lite basso, profili free Fase64 contesto 8-32k schema 1500-3500. Tool-calling da dimostrare per provider/modello; qualita inferiore Pro, reasoning off/low, max-turns/tool-calls limitati.
Rischi: INTERNAL repo privato verso trial public-only vietato; SECRET mai; prompt/tool output possono contenere dati sensibili; rate-limit/outcome_unknown; duplicazioni se retry.
Piano prova minima reversibile dopo approvazione operator: workspace copia/sandbox public, profilo free separato, provider OpenRouter free o NVIDIA, prompt sintetico, max-turns 3, max-tool-calls 3, reasoning off, niente MCP privilegiati, verifica receipts/git diff, stop 429. Successo: tool-call corretta, file/test atteso, zero dati privati, latenza/quota registrate. Fallimento: 429 ripetuto, tool schema invalido, output vuoto/qualita insufficiente, qualsiasi egress INTERNAL/SECRET.
