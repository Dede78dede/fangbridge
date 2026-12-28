# Fase 26 — Pulizia mcp-servers, coesione e matrice di coerenza globale

Data: 21 dicembre 2026. Conferma operator: pulizia e test eseguiti su `local-host`,
**nessun push**. Obiettivo: progetto omnia comprensivo e globale, coeso,
integrale e accuratamente organizzato; coerenza di tutti i server, livelli e
strati, non solo degli scarti.

## Pulizia e fix

- Backup pre-fase: `~/backups-fangbridge/fase26-pre/` (700/600).
- **F821 azzerati** (11 nomi indefiniti + 16 f-string incompatibili Python 3.10):
  definito `android_shell` via ADB, `except Exception as e` in code-agent,
  `engram_sync`→`sync_m2e`, import `asyncio`/`subprocess` in hands e
  llm-gateway, rimossa chiamata `LLMGateway` inesistente in hands,
  `ebbinghaus_weight` locale in memory, quote f-string TUI corrette.
- **Docstring complete** nei 7 moduli mancanti (distillation, gateway_proxy
  v1/v2/v3 con shebang ripristinato, mixture, roma, wikillm), con riferimenti
  a classifica/registro scarti.
- **1.393 fix ruff sicuri** in mcp-servers (W293/W291/F541/E401/F811).
  Debito residuo dichiarato: E701 1.037, E501 983, E702 725, E722 379,
  I001 223, F401 184 — lotti successivi, nessun refactor rischioso in blocco.

## Coesione documenti/metadati/flag/riferimenti

- Nuovo indice globale `docs/COESIONE.md`; README aggiornato a Fasi 0–26;
  DECISIONS e REGISTRO-SCARTI aggiornati (nessun nuovo scarto in Fase 26).
- Nuova `docs/MATRICE-COERENZA.md`: matrice L0–L4 e di tutti gli strati
  (core/profili/catalogo/classifica/trigger/hook/demoni/script/docs/config
  reali/skill/memoria/segreti) con stato verificato e residui.
- Coerenza verificata da script: nessun excluded/deprecated in profili
  attivi, nessun active fuori profilo, nessun file server mancante.
  Core 7 = 5 storici fuori catalogo per design (Engram, codebase-memory,
  sys-core, llm-gateway, meta-router) + diag + contract. Le 16 voci catalogo
  fuori dalla classifica 99 (non sperimentali) sono elencate in appendice
  alla matrice con `_status` e profili.

## Verifiche

- Contratto profili core/coding/memoria/web/proattivo/nicchia/telefono/
  privilegiato: **94/94 pass** (un fail transitorio alla prima passata,
  riverifica completa verde), nessun tool chiamato, env senza segreti.
- Fast suite: **83 passed, 3 skipped**.
- CodeWhale doctor `--probe-api`: modello DeepSeek live check passed;
  residuo segnalato: copie/backup CodeWhale vecchi sulla macchina.
- Segreti: fonte unica 700/600, 26 variabili, check OK.
- Memoria: Engram health ok, `fang-memory-search` multi-fonte funzionante.
- Full mode reale: full-access / approval never / danger-full-access,
  gate L1 e audit invariati.
- `git diff --check` pulito; scan segreti staged prima del commit.

## Residui registrati

Debito stilistico mcp-servers (sopra), mypy src, bandit, copie CodeWhale
vecchie, push Fasi 18–26 su approvazione operator, rotazione chiavi,
revoca sudo temporaneo, ExampleISP via intestatario, osservazione gateway/router.
