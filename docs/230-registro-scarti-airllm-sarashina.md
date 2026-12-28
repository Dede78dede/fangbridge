# Fase230 — Registro scarti AirLLM e Sarashina

Data: 2026-12-28. Decisione operator: entrambi scartati. Nessuna
registrazione, chiave, installazione o wiring provider in questa fase.

## AirLLM — SCARTATA

- Router commerciale: nessun token free, modelli a pagamento. Fuori dal
  criterio FangBridge free/no-card per nuovi provider shadow PUBLIC.
- Variante OSS locale: richiede GPU/VRAM per inferenza layer-wise;
  local-host e CPU-only con 3,3 GB RAM, inadatta. Nessuna installazione locale.
- Riattivazione solo con nuova evidenza: tier free stabile senza carta,
  eleggibilita EU/Italia e privacy accettabile, oppure hardware GPU
  adeguato per la variante locale; in entrambi i casi gate operator.

## Sarashina — SCARTATA per decisione operator

- Servizio riservato ai residenti in Giappone: account Italia/EU non
  eleggibile.
- Condizioni non allineate GDPR/EU e uso dei dati per training: privacy
  non accettabile per FangBridge, nemmeno shadow PUBLIC.
- Riattivazione solo con nuova evidenza: eleggibilita EU/Italia,
  condizioni GDPR-compatibili e no-training verificati; gate operator.

## Coesione

Nessun provider, componente o voce catalogo aggiunta (precedente AI21
scartata): catalogo 97, componenti 78 invariati. Registrazione in
`docs/REGISTRO-SCARTI.md`, sezione Fase230. Il candidate di sync
pubblico costruito da questa HEAD resta separato e non pubblicato:
pubblicazione solo al gate operator (pipeline Fase228).
