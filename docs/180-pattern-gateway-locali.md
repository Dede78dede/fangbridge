# 180 — Pattern gateway locali (Fase180, 2026-12-26)

## Verdetto
Implementati i pattern utili del doc179 senza gateway residente, container, secondo vault o seconda fonte di verità. Atlas resta mappa, broker/meta-router porta, executor braccio. Stato `gateway-patterns`: **shadow**, nessuna promozione default.

## Implementato
- `src/fangbridge/gateway_patterns.py` + `scripts/fang-gateway-patterns`.
- **P-G1 fingerprint/rug-pull fail-closed**: hash SHA-256 canonico di server, versione, package digest e tool (nome/titolo/descrizione/input-output schema/annotazioni). Cambio hash → `blocked_rugpull`, diff added/removed/changed/version/digest, riapprovazione operator obbligatoria. Approvazione solo `--operator-ok`, stato fuori repo `~/.local/state/fangbridge/gateway-patterns/approved.json` 700/600.
- **P-G2 profili/bundle dichiarativi**: `config/gateway-profiles.json` (matematica-governata, atlas-metarouter-shadow, coding-subset-shadow). Validazione capability esistenti, blocked/excluded vietati, data-class, web solo PUBLIC, budget RAM/schema, scope task/session, activation `operator_explicit`, rollback `core-lite`, hash profilo.
- **P-G4 registry/bundle quarantine offline**: manifest locale → candidate card con provenance/licenza/versione/digest/host remoto, scan poisoning/secret-field-name, missing evidence. Mai download/esecuzione/installazione; data-class PUBLIC finché operator non approva shadow.
- **Audit privacy-safe**: principal/delega/target canonico/policy decision/denial reason/definition hash/backend version/outcome/outcome_unknown/args hash/latenza/RAM. Payload e segreti mai persistiti; JSONL fuori repo 700/600.
- **Isolamento selettivo leggero (piano)**: systemd user scope MemoryHigh/Max/SwapMax64M/TasksMax/CPUQuota/RuntimeMaxSec, rete off o egress allowlist, mount read-only default, env allowlist nomi, timeout `outcome_unknown` senza retry cieco. Nessuna esecuzione automatica in questa fase.

## Uso
```bash
scripts/fang-gateway-patterns profiles
scripts/fang-gateway-patterns fingerprint definition.json
scripts/fang-gateway-patterns approve definition.json --operator-ok
scripts/fang-gateway-patterns verify definition.json --approved ~/.local/state/fangbridge/gateway-patterns/approved.json
scripts/fang-gateway-patterns quarantine server.json
scripts/fang-gateway-patterns isolation-plan --ram-mb 250 --network off
```

## Gate e limiti
- Descrizioni backend = dati non fidati, mai istruzioni; card Atlas curate restano superficie semantica.
- SECRET mai web/free/skill; segreti per nome dai processi, mai argomenti/log.
- ToolHive/ContextForge/Magg/registry enterprise non installati; eventuale gateway esterno solo shadow E2/E3 doc179 con gate RAM/schema/qualità.
- Promozione solo outcome reali ≥25/variante, zero critici, beneficio dimostrato, gate operator.

## Stato
Catalogo87, componenti68, docs80-181. Test Fase180/181 in CI. Commit locale, nessun push.
