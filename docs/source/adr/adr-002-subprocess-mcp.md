# ADR-002: Subprocess MCP Architecture

**Status:** Accepted (under review for v6.0 async consolidation)  
**Date:** 2026-05-22

**Decision:** Each FangBridge service runs as an independent Python subprocess communicating via MCP (JSON-RPC/stdio).

**Rationale:**
- Process isolation prevents cascading failures
- Independent lifecycle management
- Easy to develop and test individually

**Consequences:**
- Higher RAM usage (~800 MB for 8 active servers)
- Subprocess overhead for each LLM call
- Complex inter-process communication via A2A protocol

**Alternatives Considered:**
- Async coroutines within single process (RAM-efficient but coupled)
- Thread pool (GIL-limited for CPU-bound operations)
