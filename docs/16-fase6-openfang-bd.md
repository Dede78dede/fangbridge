# Fase 6 B+D — OpenFang guscio spento + sostituzione, archivio consultabile

Data: 2026-12-21. Decisione operator: B (guscio spento riattivabile) + D (sostituzione
con componenti esistenti), recupero archivio consultabile.

## Eseguito e verificato
- Snapshot prima/dopo in archivio (`snapshot.txt`): prima daemon 87,2 MB RAM
  (peak 522,0 MB), local 7,3 MB, swap usata 720 MB; dopo swap 610 MB
  (−110 MB), porte 4200/50051 chiuse.
- `~/.openfang/.env` permessi 664 → 600.
- `systemctl --user disable --now openfang-daemon.service openfang-local.service`:
  entrambe `inactive/dead`, `disabled`. Rollback:
  `systemctl --user enable --now openfang-daemon.service openfang-local.service`
  (senza fix config provider lmstudio-local torna guscio zombie).
- Servizi intatti: 4203 TUI bridge, 4204 WebSocket, 7437 Engram, 11434 Ollama.

## Archivio consultabile
`~/backups-fangbridge/openfang-archive-20261221/` (dir 700, file 600, SHA256 verificati):
- `openfang-home.tar.gz` 34,0 MB — intera `~/.openfang` dopo stop (DB consistente).
- `db-schema.json` — schema + conteggi: agents 36, sessions 36, memories 9.925,
  audit_entries 63.507, entities 192, relations 116, usage_events 0.
- Export JSONL redatti (pattern segreti/colonne sensibili): `memories.jsonl`
  9.925 righe (8,5 MB), `audit_entries.jsonl` 63.507 righe (29,0 MB),
  `agents.jsonl` 36, `sessions.jsonl` 36.
- `README.md` — consultazione (grep, query sqlite sola lettura), riattivazione,
  ripristino da tar, tabella sostituzione D.
- Dati originali intatti in `~/.openfang`: archivio è copia, non spostamento.

## Sostituzione D (nessun nuovo demone)
| Funzione OpenFang | Componente esistente |
|---|---|
| Memoria agenti | Engram 7437 + codebase-memory (core MCP) |
| Agenti/orchestrazione | CodeWhale subagent + fangbridge-meta-router |
| Gateway LLM | llm-gateway core, DeepSeek diretto + OpenRouter fallback |
| Audit decisioni | `~/.deepseek/logs/negation-audit.jsonl` (Fase 3 L1/L3) |
| Cron/hands | timer systemd user FangBridge |
| Tool sistema | sys-core core MCP, profili `fang-mcp-profile` |

## Docs e git
- README, docs/DECISIONS.md, docs/ARCHITECTURE.md aggiornati (stato spento,
  archivio, mappa D, roadmap osservazione assenza d'uso).
- Commit locale `9dd17bc` (3 file docs, scan segreti pulito), nessun push,
  avanti 1 su origin. Modifiche runtime preesistenti non committate.

## Pendente
Osservare 1–2 settimane se manca qualcosa; poi eliminazione definitiva (A)
oppure integrazione limitata (C) solo con caso d'uso nominato. Push commit
richiede approvazione operator, repo privato.
