# FangBridge memory core

Non-authoritative state: verify `config/component-state.json` and runtime.
Core-lite live is 3 MCP servers: codebase-memory, Engram slim
search/save, fangbridge-contract. Catalog/profiles/shadow/blocked entries
are not active by default.

Discoverability: `scripts/fang-discover route "<need>"` returns max 3
candidates with RAM/schema/token/data-class gates; local skill registry
max 3, no auto-install. Capability Atlas + broker:
`scripts/fang-capability search|show|plan|use|status`.

Routing: public data may use free tiers first; internal exploration uses
a fast paid model; execution and critical/review use the strong model;
secret data never goes to free/trial/web routes. Local tiny models are
never the agent.

Budget: headless wrapper hard cap 50k cache-miss per phase; interactive
session is persistent multi-turn with a 250k cache-miss soft
alert/checkpoint/auto-compact — never a forced new chat for budget.

The operator owns push/spending/registration/secret gates. The system
must work standalone under the operator's control; any external reviewer
is optional, never a bottleneck. Shadow/opt-in promotion requires real
outcomes and an explicit operator gate.
