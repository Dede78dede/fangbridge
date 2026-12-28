# FangBridge Changelog

## v6.5.0 — FINAL (2026-05-28)

### Quality Gates
- ✅ 1527 tests, 0 failures, 15/15 phases green
- ✅ Coverage: 81% (all 26 modules >70%)
- ✅ Mypy: 0 errors, 55 type:ignore (reduced from 161)
- ✅ MCP: 75 servers enabled, 0 broken
- ✅ E2E: 11 tests across 3 levels
- ✅ Property: 31 Hypothesis tests
- ✅ Benchmark: +0.3% (not significant)

### New Features
- SafeSqrt + Sigmoid in math_utils
- 4-tier testing strategy (unit, integration, E2E, property)
- 8 new test files covering TUI, Claw, Daemon, ONNX, API, Doctest
- Mutation scan script with string/docstring filtering
- Ultimate test cycle (18 phases, ~90 min)
- Verification script (15 phases, ~13 min)
- TEST_REGISTRY.md with full test inventory

### Bug Fixes
- RRF division by zero in hybrid_search (k-rank+1 → k+rank+1)
- Pint ECONOMY trigger inverted (> → <)
- from __future__ imports ordering in logging.py
- ebbinghaus_weight import in test_massive_edge.py
- Gateway return type compatibility

### Known Issues
- 55 mypy type:ignore (structural SQLite/forward-refs)
- Mutation report 47% (string filter in mutation_scan.py, not in mutation_all.py)
- 2 MCP servers deferred (OpenFang, tui-live)

## v6.4.0 — Alpha (2026-05-24)
- Initial quality gates infrastructure
- MCP server rehabilitation (14→0 disabled)
- Coverage push 46% → 56%
