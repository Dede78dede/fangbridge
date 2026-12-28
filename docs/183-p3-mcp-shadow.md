# Fase183 P3 MCP shadow (2026-12-26)

Stato: shadow, profilo metarouter esplicito, core-lite invariato, nessuna promozione default/push. Rollback: legacy initialize/core-lite, rimuovi profilo metarouter.

## Implementato
- fang_mcp_common opt-in stateless: server/discover senza sessione, _meta protocolVersion validato, legacy 2024-11-05/2025-03-26/2025-06-18/2025-11-25 fallback, versione ignota deny.
- tools/list cache metadata: cacheScope public, ttlMs 60000, definitionHash SHA-256; drift definizioni resta fingerprint/rug-pull Fase180 fail-closed.
- notifications/cancelled, timeout e MRTR/input_required: outcome_unknown, retry=false, checkpoint/status, nessun retry cieco.
- Meta-router shadow dichiara extensions skills-digest shadow approval operator e tasks not_declared; 5 tool invariati.
- Skills over MCP: solo digest approvato, mismatch blocked, hook richiede operator-ok, mai auto-trust remoto.
- Tasks: solo capability dichiarata dal server; assente = blocked_not_declared.
- OAuth: solo direct issuer HTTPS + CIMD HTTPS senza credenziali URL, issuer mismatch deny; plugin-bundled deny.
- CLI scripts/fang-mcp-shadow-p3 conformance|ab|discover. Catalogo89 componenti70 docs80-183.

## Evidenze
- Conformance locale 14/14: meta stateless/legacy/unknown, discover, list cache, hash drift, cancel/MRTR, skill digest/hooks, tasks, OAuth plugin/direct.
- A/B protocollo dichiarato, nessun token modello: legacy 4 turni token-proxy776 latenza961,5ms PSS16,5MB errori0; stateless 3 turni token-proxy900 latenza964,4ms PSS16,4MB errori0.
- Verdetto onesto: stateless risparmia 1 turno handshake ma costa +124 token-proxy discover/meta/cache in questa prova; beneficio possibile solo con list cache riusata e client reale. Nessun risparmio input dimostrato, keep shadow.
- Promozione solo A/B reale >=25/variante, qualita non inferiore, zero critici/SECRET egress, beneficio miss/turni dimostrato, gate operator. Apps UI TUI e Tasks client CodeWhale non assunti.
