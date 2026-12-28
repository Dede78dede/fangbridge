# 129 — Fase91 provider free shadow PUBLIC

Data 2026-12-25. operator: risolvere residui Fasi91-96. Nessuna
registrazione/spesa/chiave da Muse; chiavi Inferway/Malibu assenti nella
fonte segreti (verificati solo nomi, file mode600).

## Verifica ufficiale aggiornata

- Inferway: free no-card claim ufficiale 1,5M token-equivalenti/giorno
  Qwen4 35B-A3B Uncensored, reset 00:00 UTC, OpenAI-compat
  https://api.inferway.ai/v1, streaming/tools dichiarati. Privacy claim
  in-memory/ZDR self-hosted, metadata <=90g, prefix cache condivisa,
  emergency routing ZDR non verificata. EU/Italia non verificata.
  Fonti: https://inferway.ai/ https://inferway.ai/docs
  https://inferway.ai/privacy https://inferway.ai/terms
- Malibu: free Google/GitHub claim 1M token/giorno modelli Apple Silicon
  eleggibili, reset UTC, https://api.malibu.tech/v1, tool/structured
  dichiarati. Free NON TEE: Mac community, prompt RAM host, cache ~12h,
  log ~14g; TEE/ZDR solo route a pagamento. Mai INTERNAL/SECRET/PII.
  Fonti: https://malibu.tech/uncensored/
  https://malibu.tech/docs/getting-started/api-key
  https://malibu.tech/privacy/ https://malibu.tech/terms/
- freelm: libreria MIT 0.7.6 PyPI 2026-12-25, router locale chiavi
  esistenti, nessuna quota propria, FREELM_KEYLESS=0. Benchmark isolato
  pin/hash in Fase91b/doc135 se installato; duplicazione router da battere.
  Fonti: https://pypi.org/project/freelm/
  https://shahriarlabs.com/products/freelm/docs/

## DONE dimostrato

- `src/fangbridge/provider_shadow.py`: registry, status key-present per
  nome, request streaming+usage, parse error late-commit Inferway,
  eval 4 prompt PUBLIC json/tool/reason/italiano, transport mock/live.
- `scripts/fang-provider-shadow status|register|eval [--live]`: live
  rifiuta senza chiave processo; mock offline.
- free-pool: provider inferway-free/malibu-free solo alias
  `shadow-public-eval`, mai emergency/live, quota tpd/reset documentati.
- Sequenza operator: `scripts/fang-provider-shadow register --provider
  inferway|malibu`; stop se carta/quota diversa/EU rifiutata/termini KO;
  salva INFERWAY_API_KEY/MALIBU_API_KEY in secrets.env 600, mai chat/git;
  Inferway Free tier only, Malibu allowlist modello free+budget zero.

## BLOCKED gate reale

Registrazione/account/quota effettiva/tool-calling modello free: solo
operator puo crearli. Dopo chiave: eval live PUBLIC, latenza/tool/429,
promozione shadow->alias live solo A/B Fase92 + gate operator.

Rollback: revert commit Fase91; alias shadow rimuovibile, nessuna chiave.
