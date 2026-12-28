# FangBridge P2 — Documentazione

> Completato: 2026-05-16
> OpenFang: 0.6.9
> DeepSeek TUI: 0.8.38

## Architettura

```
DeepSeek TUI (Control) ←→ MCP ←→ OpenFang (Agent OS)
         │                           │
    sys-core (8 tool)          30 agenti autonomi
    3 automazioni              65 tool MCP esposti
    3 sub-agenti               7 Hands pre-costruite
         │                           │
         └────── systemd ────────────┘
              fangbridge-health.timer (hourly)
```

## Componenti installati

| Componente | Percorso | Dimensione |
|---|---|---|
| OpenFang binary | `~/.openfang/bin/openfang` | 63 MB |
| Config OpenFang | `~/.openfang/config.toml` | provider: deepseek |
| Env API key | `~/.openfang/.env` | DEEPSEEK_API_KEY |
| Timer health | `~/.config/systemd/user/fangbridge-health.*` | hourly |

## MCP Bridge

- **Endpoint**: `http://127.0.0.1:4200/mcp` (POST, JSON-RPC)
- **DeepSeek registrazione**: `~/.deepseek/mcp.json` → server "OpenFang"
- **65 tool esposti** tra cui: agent_spawn, agent_list, agent_kill, memory_store, web_search, web_fetch, shell_exec, file_read/write

## Comandi rapidi

```bash
# PATH
export PATH="$HOME/.openfang/bin:$PATH"

# Stato
openfang status

# Avvio/stop daemon
openfang start
openfang stop

# Agenti
openfang agent list
openfang agent spawn --name test --prompt "Ciao"

# MCP (stdio mode)
openfang mcp

# Health check manuale
~/.deepseek/automations/automations/health-check.sh
```

## Rollback

```bash
# Script completo
bash ~/.deepseek/backups/p2-20260516-174350/rollback.sh

# Manuale
openfang stop
rm -rf ~/.openfang
systemctl --user stop fangbridge-health.timer
systemctl --user disable fangbridge-health.timer
rm ~/.config/systemd/user/fangbridge-health.*
cp ~/.deepseek/backups/p2-20260516-174350/mcp.json.bak ~/.deepseek/mcp.json
```

## Risorse

- RAM daemon: ~40MB a riposo (impatto trascurabile)
- 30 agenti pre-caricati su DeepSeek API
- Timer health: ogni ora (RAM < 200MB o disco > 90% → alert desktop)
