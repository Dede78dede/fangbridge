# 0012 — Export OTel GenAI come JSONL locale, off di default, niente SDK/collector

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 (Fase 41), approvata da operator

## Contesto

Sei sorgenti metriche JSONL esistenti (gateway/router, turn_usage,
routing, mcp_calls, proposte proattive, audit negazioni) con schemi
propri e rischi di contenuto (`features` derivato dal prompt, testi
di errore, id di sessione). RAM di local-host ~3,4 GiB: SDK OpenTelemetry
+ collector/backend sarebbero piattaforma pesante per un bisogno
locale di schema stabile e interoperabile.

## Decisione

Export **JSONL locale stdlib-only**, schema versionato
`fangbridge.otel-genai/1`, attributi GenAI semantic conventions dove
esiste equivalente e namespace `fangbridge.*` dichiarato per il
resto. Mapping **allowlist-only**: campi non elencati scartati, mai
prompt/contenuti/testi di errore, id sessione solo hash. **Off di
default**: serve `--enable` o `FANG_OTEL_GENAI_EXPORT=1`; file 0600
scelto dal chiamante; nessuna rete, demone o dipendenza nuova.
Implementazione: `src/fangbridge/utils/otel_genai.py` +
`scripts/fang-otel-export` (report docs/61).

## Conseguenze

Schema stabile consumabile in futuro da un collector OTLP senza
riscrivere le sorgenti; costo runtime zero finche' spento. Non e'
telemetria live: niente tracing distribuito ne' metriche aggregate
finche' non c'e' un consumatore reale.

## Conferma / riapertura

Test canarino e off-di-default in `tests/test_fase41_otel_genai.py`.
Riapertura (SDK/collector/OTLP) solo con consumatore concreto e RAM
misurata, con nuovo ADR che supersede questo.
