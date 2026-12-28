# 208 Capability Passport shadow DeepSeek/CodeWhale (2026-12-28)

operator: continuare analisi Qwen applicata a DeepSeek che vive in
CodeWhale/FangBridge. Implementazione shadow zero-pay, nessuna
promozione/default/spesa.

- Registry `config/capability-passports.json`: 15 passport
  DeepSeek V4 Pro/CodeWhale, core-lite, Atlas, allocatore,
  meta-router, executor, SymPy, Inferway/Baseten/Malibu/Manus.
- Ogni passport: stato epistemico, fonte/probe date/TTL, envelope
  token/tempo/RAM/tool/retry/output, egress classe dati x
  destinazione x scopo, negative capability, fallback/rollback.
- Probe `scripts/fang-passport probe`: locali reali argv fissi
  Python/Git/CodeWhale version/allocatore/SymPy; rete/provider 0,
  segreti letti 0. Provider free/trial: evidenza eval cached con TTL,
  nuovo probe PUBLIC separato ed economico.
- Allocatore corsie arricchisce piano con passport + decisione egress;
  Atlas arricchisce card note con passport summary. SECRET mai
  web/free/modello, INTERNAL mai free, default egress deny.
- Envelope: piano oltre limiti viene frammentato con checkpoint;
  RAM oltre limite richiede riduzione/serializzazione, retry cieco
  outcome_unknown vietato.
- Promozione readiness = passport fresco/completo + outcome appaiati
  gate operator beneficio mediano >=10%, qualita non inferiore, zero
  critici, latenza/turni senza regressione. Eligible non promuove.
- Rollback: rimuovere passport/CLI, core-lite + CLI broker invariati.
