# 70 — Fase 51: wiring provider free-pool, audit nomi key, capability card minime

Data: 2026-12-22, ~18:38 CET. Esecutore CodeWhale, revisore Muse (verifica
indipendente a seguire), owner/gate operator. Scope: SOLO Fase 51, poi fermo.
Nessuna registrazione, nessuna cancellazione definitiva, nessun paid fallback,
nessun cambio provider/modello CodeWhale. Chiavi usate per NOME dalla fonte
segreti unificata `~/.config/fangbridge/secrets.env` (valori mai letti/stampati/
loggati/committati). File Desktop `DeepSeek Key` NON toccato.

## 1. Stato chiavi e alias [dimostrato]

- Nomi presenti nella fonte segreti (solo nomi, da `~/bin/fang-secrets list`):
  CONTEXT7_API_KEY, GROQ_API_KEY, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_KEY,
  OPENROUTER_API_KEY + molte altre (matrice §3). Nessuna rimigrazione.
- **Alias Cloudflare**: il codice/config free_pool richiede
  `CLOUDFLARE_API_TOKEN` (convenzione Workers AI), la fonte espone
  `CLOUDFLARE_API_KEY`. Risolto in `free_pool.pool.ENV_ALIASES` per NOME, mai
  valore. Il base_url `…/accounts/{ACCOUNT_ID}/ai/v1` risolve `{ACCOUNT_ID}` da
  `CLOUDFLARE_ACCOUNT_ID` a runtime (errore esplicito se assente).
- **User-Agent trasporto**: urllib di default (`Python-urllib/…`) è respinto da
  Cloudflare con error 1010 su Groq/OpenRouter/Context7. Fissato UA CLI
  `curl/8.5.0` nel trasporto `_http` e nel contract test. [dimostrato: 403/1010
  senza UA → 200 con UA]

## 2. Wiring free_pool (diff da Sprint 50)

- `Quota.neurons_daily` (float) — Cloudflare 10.000 Neurons/giorno dichiarati.
- `Ledger`: colonna `neurons` (REAL, nullable), `record(neurons=…)`,
  `neurons_window(provider, seconds)` (somma Neurons misurati, solo status 200).
- `FreePool._quota_ok`: oltre alle quote token, blocca se `neurons_window >=
  neurons_daily`. Nessun fallback paid (invariante §2.1 invariata).
- `FreePool._http`: `_env_value()` (alias), `_resolve_base_url()` (template),
  User-Agent; `chat()` estrae Neurons dalla risposta e li registra nel ledger.
- `_extract_neurons`: cerca `usage.neurons` (OpenAI-compat, verificato),
  `usage.neuron_count`, `result.usage.neurons/neuron_count`, `result.neurons`,
  `neurons` top-level. Se assente → None (stima dichiarata: tetto giornaliero +
  quote token), mai valori inventati.
- Config `config/free-pool.toml`: `cloudflare.quota.neurons_daily = 10000`;
  `groq.model` → `openai/gpt-oss-20b` (verificato free; `llama-3.3-70b-versatile`
  non più nell'elenco free Groq). `pool.enabled=false` INVARIATO (attivazione =
  osservazione Fase 52, non qui).
- Classe dati: tutti i provider `public`. Privacy/ZDR **non verificata con
  evidenza documentata** → `internal` resta bloccato (nessuna elevazione).

## 3. Matrice audit nomi key esistenti

Status legenda: `presente` = nome nella fonte segreti; `testato` = contract test
live Fase 51 (o verifica Muse 18:00-18:04) con esito; `non testato` = nome
presente, nessuna chiamata live in Fase 51 (motivo in colonna).

| Nome | Presente | Stato | Motivo / gate |
|---|---|---|---|
| GROQ_API_KEY | sì | **testato** | models 200 (11) + chat tiny 200 (Fase 51) |
| CONTEXT7_API_KEY | sì | **testato** | MCP initialize 200, protocol 2024-11-05 (Fase 51) |
| CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_KEY | sì | **testato** | models/search 200 (54) + chat tiny 200, Neurons esposti (Fase 51) |
| OPENROUTER_API_KEY | sì | **testato** | auth/key 200, is_free_tier true (Fase 51) |
| DEEPSEEK_API_KEY | sì | non testato qui | provider CodeWhale in uso; divieto cambio provider/modello — fuori free_pool |
| GEMINI_API_KEY | sì | non testato | endpoint noto+free+leggero; gate: verifica live in Fase 53/54 se gap |
| TAVILY_API_KEY | sì | non testato | endpoint noto (search, ~1000 crediti/mese); gate: Fase 54 search |
| ZHIPU_API_KEY | sì | non testato | endpoint noto; gate: Fase 53/54 (nota: ≠ ZAI_API_KEY di zai-flash) |
| COHERE_API_KEY | sì | non testato | endpoint noto free; gate: Fase 53/54 se gap |
| SAMBANOVA_API_KEY | sì | non testato | endpoint noto; gate: Fase 53/54 |
| SILICONFLOW_API_KEY | sì | non testato | endpoint noto; gate: Fase 53/54 |
| TOGETHER_API_KEY | sì | non testato | endpoint noto; doc 77 §6 lo esclude da no-card — gate: verifica eleggibilità |
| NVIDIA_API_KEY (+ LEGACY_ENV) | sì | non testato | 2 valori: secrets.env (recente) + legacy da ruotare/verificare (README fonte); gate |
| KIMI_API_KEY | sì | non testato | endpoint noto; gate: Fase 53/54 |
| GITHUB_TOKEN, HUGGINGFACE_TOKEN, GOOGLE_CLOUD_KEY, FIREBASE_BROWSER_KEY, BLUESMINDS_API_KEY, BYTEZ_API_KEY, JULES_API_KEY, LONGCAT_API_KEY, NGROK_AUTHTOKEN, VERTEX_EXPRESS_API_KEY, WAVLINK_ADMIN_PASSWORD | sì | non testato | chiavi infra/altro, non provider LLM free_pool — fuori scope |

Gap segnalato: `zai-flash` in `free-pool.toml` usa `ZAI_API_KEY`, ma la fonte
segreti **non** contiene `ZAI_API_KEY` (c'è solo ZHIPU_API_KEY, diverso). Gap
pre-esistente, fuori dai 4 contract test; zai-flash non è selezionabile finché
la chiave non esiste → registrato, non risolto (decisione operator/riuso in fase
successiva).

## 4. Contract test live opt-in (separato da CI)

`scripts/fang-fase51-smoke` (gira solo con `FANG_FASE51_SMOKE=1`, default off),
invocazione `~/bin/fang-secrets run -- python3 scripts/fang-fase51-smoke`.
Registra ogni check nel ledger SQLite `~/.deepseek/logs/free-pool-contract-ledger.sqlite3`
(0600, fuori repo) senza contenuti/segreti; stampa solo metadati; nessun retry
in loop (401/403/429/5xx = esiti definitivi registrati). Esito Fase 51:

- groq.models 200 (11 modelli) · groq.chat 200 (via FreePool, wiring reale)
- context7.initialize 200 protocol 2024-11-05 (hosted `mcp.context7.com/mcp`,
  Accept `application/json, text/event-stream`, SSE parsed)
- cloudflare.models 200 (54) · cloudflare.chat 200, `usage.neurons` esposto
  (0.36–1.55 Neurons/richiesta nei probe)
- openrouter.key 200 is_free_tier true
- transport_failures=0, costi zero (solo tier free), max 2 richieste/provider.

Test pytest opt-in: `tests/test_fase51_contract.py` (skip di default).
Context7 wiring profilo: `mcp-profiles/web.json` voce `context7` (opt-in, mai
core) via `fang-mcp-run` + npx `@upstash/context7-mcp`; secret map
`~/.config/fangbridge/mcp-secret-map.json` → `"Context7": ["CONTEXT7_API_KEY"]`.
Verificato anche via `scripts/fang-mcp-contract-test`: PASS 61/61 (60/60 + 1).

## 5. Capability card minime (doc 86, nessun framework)

`config/free-pool.capabilities.json` — card statiche per 4 provider: identità
(`provider.groq`, `provider.cloudflare`, `provider.openrouter-free`,
`mcp.context7`), tipo, classe dati, policy hint, evidenza contract test,
`verified_on`. Struttura validata da `tests/test_fase51_wiring.py`. Il contratto/
validatore canonico completo arriva nella sotto-fase capability (dopo 51), non
qui (niente nuovo framework, per vincolo).

## 6. Test Fase48 mcp.json: 3 vs 7 server — DOCUMENTAZIONE (decisione operator)

Fatto (non deciso qui): `tests/test_fase48_revisione.py::test_nessuna_wiring_nuova`
fallisce perché `mcp.json` (gitignored, runtime locale) ha 3 server core-lite,
il test ne aspetta 7 (core pieno Fase 48). Pre-esistente a Sprint 50, non
toccato.

Opzioni per operator:
- **(A) Ripristinare 7 server core** in `mcp.json` (allineare il runtime al
  core pieno Fase 48). Costo: RAM/peso su local-host 3,3 GB; contraddice la scelta
  core-lite in uso (Sprint 0/1).
- **(B) Aggiornare il test** a 3 server core-lite (allineare il test alla
  configurazione reale core-lite, con commento su perché 3 non 7).
- **(C) Test parametrico**: accettare 3 o 7 a seconda del profilo attivo, con
  assert esplicito su entrambe le varianti documentate.

Evidenza: `mcp.json` attuale = codebase-memory + Engram + fangbridge-contract
(3, core-lite). Nessun altro test dipende da 7 server. Scelta = operator.

## 7. Decisioni pendenti operator

- Verifica dashboard Cloudflare piano free/quote (registrazione non necessaria,
  ma conferma quota 10.000 Neurons/giorno e nessun piano Paid attivo).
- Rimozione file `~/Desktop/DeepSeek Key` (chiavi migrate e testate; solo
  operator rimuove).
- Test Fase48 3/7 server (opzioni §6).
- Push commit locali (solo repo privato verificato PRIVATE subito prima).
- zai-flash `ZAI_API_KEY` assente (registrare/riusare/rimuovere provider).
- Rotazione `NVIDIA_API_KEY_LEGACY_ENV` (valore duplicato legacy).

## 8. Prossimo passo

FERMO al gate Fase 51. NON iniziare sotto-fase capability (contratto/validatore
card, eval discovery) né Fase 52 (osservazione daily 14 giorni) finché operator/
Muse non danno via libera. Revisione indipendente Muse a seguire.
