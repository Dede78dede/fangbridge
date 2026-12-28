# 133 — Fase95 retrieval, voice, code intelligence

Data 2026-12-25. operator conferma DiffCI binario/backtest.

## DONE dimostrato

- Retrieval: FTS5 locale INTERNAL default, embed Cohere/Cloudflare shadow
  PUBLIC cache/ledger; vector residente scartato RAM/beneficio.
- freelm 0.7.6 MIT wheel sha256 39099dc4... installata venv isolata
  19MB, help ok, FREELM_KEYLESS=0 wrapper. Benchmark live PUBLIC vs
  free-pool non ancora: doctor consuma quota chiavi, A/B Fase92 gate.
- jscpd 5.4.4 MIT npm integrity registrata, prefix isolato 52MB,
  clone sintetico trovato, RSS49MB 0,11s, wrapper opt-in.
- markitdown 0.1.10 wheel sha256 06972598... venv isolata 206MB,
  HTML sintetico convertito RSS106MB 1,48s, wrapper file locale opt-in.
- DiffCI 0.3.105 gia pinnato: observe exit0 verdict FULL, graph UNSAFE,
  selection 33/317 ma full validation, 12,2s. Backtest clone pulito
  30 commit select in corso/completato doc135 con conteggio finale;
  failure-recall non dimostrato perche verdict FULL/UNSAFE e ground
  truth failure assente. Resta blocked/manual opt-in, egress no-send.
- Serena 2.1.0 read-only 8 tool: riprova sintetica exit0 ma RAM tree
  sampler sopra gate; evidenza prior PSS278MB>250. Wrapper disabled.

## BLOCKED motivati

- Kokoro: kokoro-onnx 0.6.1 requires Python <3.14, local-host 3.14.4.
  Installare Python3.13/model q8 solo se operator vuole voice; RTF/RSS/
  italiano giudizio operator. Niente PyTorch residente/daemon.
- DiffCI promozione: UNSAFE/FULL, nessun risparmio dimostrato.
- Serena promozione: RAM FAIL, codebase-memory default piu leggero.
- freelm live router: duplicazione free-pool, benchmark A/B pending.

Rollback: rimuovi prefix isolati fuori repo / revert commit.

Evidenza DiffCI backtest: clone pulito, 30 commit select exit0 30/30,
292,8s totali ~9,8s/commit, no-send. Observe verdict FULL/UNSAFE quindi
failure-recall/risparmio NON dimostrati; blocked motivato.
