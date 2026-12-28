# 119 — vNext R2 process/health/registry/MCP adapter

Data 2026-12-25. Da R0/R1 82f5d94, roadmap117 Fase93/94. Nessun
CodeWhale (divieto fino 2026-12-26), nessun push, pinning esclusa.

Finding verificati HEAD reale e fix:
- PROC-005: run_bounded cap solo dopo communicate e clock wall. Fix
  selector streaming, cap byte durante lettura, monotonic deadline,
  TERM/grace/KILL process-group, wait/reap sempre, truncated flags.
- HEALTH-006: handshake senza notifications/initialized, kill senza
  reap, primi 9 per ordine config. Fix lifecycle completo, bounded
  runner, core esplicito codebase-memory/Engram/fangbridge-contract.
- MCP-013: adapter src senza initialize/notification/ping/schema.
  fang_mcp_common resta canonico nuovi server; adapter legacy async
  allineato lifecycle/errori/schema da signature/metadata.
- Dispatch: call_server subprocess.run capture illimitata, python3
  assunto, niente handshake. Fix run_bounded, command+args registry,
  path python/binary, initialize/initialized/tools-call id2.
- REGISTRY-009: builder assente nel percorso citato; rebuild legacy
  solo python, workers15, write non atomico, perde binary. Fix writer
  esplicito unico, workers max4, command+args, lifecycle strict,
  registry/tool ordinati, canonical hash senza provenance volatile,
  write atomico. Discovery runtime resta read-only.

Test tests/test_fase119_vnext_r2.py offline. Rollback revert commit.
Residui R3 intent unico, R4 memory owner, R5 quota/provider, R6 hook
scheduler, R7 packaging/CI, R8 E2E/soak/restore mappati roadmap117.
