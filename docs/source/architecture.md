# Architecture

## 8-Layer Mesh

FangBridge is a distributed AI agent operating system organized into 8 layers:

| Layer | Name | Servers | Purpose |
|-------|------|---------|---------|
| L0 | Infrastructure | 5 | Error boundary, circuit breaker, rate limiter |
| L1 | Core Services | 7 | Memory, gateway, router, session |
| L2 | Code Intelligence | 6 | Agent, writer, quality, security |
| L3 | System Ops | 9 | Sentinel, predictive, doctor, hands |
| L4 | Integration | 7 | A2A, cross-level, engram, websocket |
| L5 | Autonomy | 7 | Epistemic, policy, contracts, planner |
| L6 | External | 5 | Auth, PR, SSH, telegram, MCP gen |
| L7 | Dashboards | 3 | TUI bridge, websocket, live monitor |

## Communication Protocols

- **MCP (JSON-RPC/stdio)**: All 58 micro-services
- **A2A Protocol**: Direct server-to-server (7 routes)
- **SSE/WebSocket**: Real-time dashboard events
- **D-Bus**: System event integration
- **gRPC**: OpenFang daemon bridge
