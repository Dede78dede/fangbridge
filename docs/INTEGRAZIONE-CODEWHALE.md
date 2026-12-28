# Integrazione CodeWhale efficace (Fase 10)

CodeWhale unica interfaccia, FangBridge backend, OpenFang archivio.
- Core MCP 5 via wrapper least-privilege: vedi `docs/SECRETS.md`.
- Profili MCP da TUI/shell: `fang-mcp-profile list|show <profilo>|apply <profilo>` poi riavviare CodeWhale.
- Archivio OpenFang: `openfang-search "termine"` (grep JSONL memories/audit, max 50 righe).
- Segreti per agenti: `fang-secrets run -- <comando>` con approvazione, mai stampare valori.
