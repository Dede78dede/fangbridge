# FangBridge v4.10 — Autonomous AI Operating Layer

Ubuntu-native AI agent system with 36 MCP servers, 9 LLM providers (all free), cognitive memory, 13 autonomous Hands, D-Bus integration, and real-time dashboard.

## Architecture

```
User → Prompt Optimizer → Semantic Router → Smart Router(26 rules)
     → Memory v6 (FTS5+RRF+TwoTrace) + Engram Graph
     → Gateway v11 (async ensemble, 9 providers)
     → Audit → Memory Store → Engram Save
```

## Components

| Layer | Servers | Tools |
|---|---|---|
| Memory | memory, engram-bridge, contract, session, snapshot | 20+ |
| Code | code, writer, code-agent | 15+ |
| Autonomy | consciousness, hands, orchestrator, predictive, openfang-bridge | 25+ |
| System | os, dbus-bridge, unified, cross, db | 20+ |
| Diagnostic | doctor, sentinel, diag, evo, optimizer | 15+ |
| Routing | llm-gateway, semantic-router, prompt-opt | 10+ |
| Governance | policy, audit | 5+ |

## LLM Providers (9 total, 9 FREE)

1. DeepSeek (v4-pro) — paid
2. Groq (llama-3.3-70b) — free
3. Gemini 2.5 Flash — free (500/day)
4. Phi-4 (Microsoft) — free via OpenRouter
5. OpenRouter/free — 25 models free
6. OpenRouter (gemma-4-26b) — free
7. NVIDIA DGX (nemotron-70b) — free (5000 credits)
8. OllamaFreeAPI (qwen2.5:7b) — free
9. GPT4Free (gpt-4o-mini) — free

## Quick Start

```bash
# Install dependencies
pip install --break-system-packages onnxruntime dbus-fast numpy

# Start all services
systemctl --user start fangbridge-autostart.service

# Live dashboard
python3 ~/.deepseek/mcp-servers/fangbridge_tui_live.py

# TUI
deepseek-tui
```

## Ubuntu Optimizations

- Kernel: swappiness=5, dirty_ratio=5, vfs_cache_pressure=50
- Boot: 4 services disabled (cups, ModemManager, avahi, whoopsie)
- TTY1: auto-login + FangBridge startup
- Timers: sentinel(15min), health(1h), rule-learner(daily), jules(3h)

## File Structure

```
~/.deepseek/
├── mcp-servers/       (36 Python MCP servers)
├── automations/        (15 scripts)
├── config.toml         (DeepSeek TUI config)
├── hooks/              (pre-turn, post-turn)
├── data/               (SQLite DBs, backups, history)
├── logs/               (D-Bus events, health checks)
├── FANGBRIDGE_REGISTRY.json
├── CAPABILITY-REGISTRY.txt
└── FUTURE-DEVELOPMENT-REGISTRY.txt
```

## Test Suite

26/26 passing (100%) — syntax, integration, security, memory, gateway

## Cost

$0/month for 95% of queries (7 free LLM providers + local compute)
