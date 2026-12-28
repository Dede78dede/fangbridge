# 94 — Fase70 mcpproxy-go shadow

Data: 2026-12-24. operator gate, Muse esecuzione/verifica. Nessun push,
DeepSeek paid o live/default. Pinning doc esclusa.

## Artefatto auditato
- smart-mcp-proxy/mcpproxy-go v0.78.1, MIT, commit upstream main
  86597727da001d18958b2ca26e3125502e8856e9 al controllo.
- Tarball linux-amd64 SHA256
  2d8670d3ee1b3d028eb57201eafff28ea073877cfb4192d19627ca140e89bc4f,
  verificato contro checksums.txt release.
- Binario estratto 72.941.730 byte, SHA256
  5035e2fae14822d04b57f2d1e074a8470ae1954b160bf1b0a6ff12feef39196b.
- Installazione isolata utente:
  ~/.local/share/fangbridge-shadow/mcpproxy-v0.78.1, processo fermato.
  Rollback: rimuovere quella directory; nessuna config CodeWhale toccata.

## Config shadow
Loopback 127.0.0.1:18765, read-only, management disabilitato,
telemetry.enabled=false + MCPPROXY_TELEMETRY=false + DO_NOT_TRACK=1,
trust_mode=manual, quarantine attiva, Docker/deep scanner off
(isolation none, baseline in-process), env upstream vuota.
Upstream sintetici: canary 45 tool read-only approvati esplicitamente
quarantined=false; poison 1 tool poisoning senza chiave quarantined,
quindi admission gate manual.

## Misure local-host
- Startup: listener pronto dopo circa 43 s (ConfigService delay).
- RSS: 63,0 MB iniziale, 139,6 MB dopo startup, 155,9 MB dopo eval.
  Gate RSS residente <=150 MB: FAIL.
- Proxy tools esposti: 14. Schema JSON 31.887 char, circa 7.972 token
  con stima char/4. Gate schema netto non crescente vs skill registry
  circa 148 token e core-lite: FAIL netto.
- Discovery BM25: recall@3 benigno 1.0 su 10 query etichettate,
  latenza mediana 21 ms, max 25 ms.
- Tool-poisoning canary: evil_helper non restituito, server poison
  quarantinato e rimosso da indice: PASS.
- Egress: solo loopback osservato, telemetry disabled by environment,
  Docker scanner skipped. Update checker/TPA refresher background
  restano superficie da disabilitare/verificare prima di eventuale live.

## Confronto
Meta-router/capability/skill registry interni sono molto piu leggeri in
schema e RSS, gia integrati con classi dati/policy FangBridge.
mcpproxy-go offre quarantine/review/audit maturi e discovery efficace,
ma duplica policy/gateway, aggiunge Web UI/code_execution/credentials/
profiles surface, binario 73 MB e RSS oltre gate su local-host 3,3 GB.

## Verdetto
OSSERVA / NON ADOTTARE live o shadow residente ora. Tenere solo come
riferimento quarantine/tool-poisoning e possibile laboratorio isolato
on-demand se schema puo essere potata e RSS ridotta sotto gate.
Kill criteria gia colpiti: RSS >150 MB e schema netto crescente.
Prossimo P0 piu leggero: deja-vu offline o headroom offline eval.
