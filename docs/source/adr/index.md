# Architecture Decision Records

Legacy maggio 2026. Gli ADR nuovi (da 0005, Fase 40) vivono in
`docs/adr/` con indice `docs/adr/README.md`; qui resta solo il
materiale storico Sphinx. ADR-0003 (Free-First Routing) e ADR-0004
(Two-Trace Memory) erano referenziati in toctree ma i file non
sono mai stati scritti: rimossi dal toctree in Fase 40.

```{toctree}
:maxdepth: 1

adr-002-subprocess-mcp
```

## ADR-001: Stdlib-First Design

**Status:** Accepted
**Date:** 2026-05-22

**Decision:** FangBridge uses Python standard library wherever possible. External dependencies are added only when no stdlib alternative exists.

**Rationale:**
- Minimizes supply chain attack surface
- Simplifies deployment (no `pip install` required for basic operation)
- Reduces version conflict risk

**Consequences:**
- HTTP calls use `urllib` instead of `requests`
- Logging uses custom JSON instead of `structlog` (mitigated in v6.0)
- Vector math uses pure Python instead of `numpy` (with optional numpy acceleration)
