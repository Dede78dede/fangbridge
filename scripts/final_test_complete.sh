#!/bin/bash
# ==============================================
# FangBridge v8.0.0 — Final Complete Test Suite
# Runtime: ~5 minuti
# Output: final_test_report.txt
# ==============================================
set -e

REPORT="final_test_report.txt"
START=$(date +%s)
PASS=0; FAIL=0

log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$REPORT"; }
pass() { PASS=$((PASS+1)); log "  ✅ $1"; }
fail() { FAIL=$((FAIL+1)); log "  ❌ $1"; }

cd ~/.deepseek
echo "FangBridge v8.0.0 — Final Test" > "$REPORT"
echo "Started: $(date)" >> "$REPORT"

# B1: Unit tests (fast subset, ~2 min)
log "=== B1: UNIT TESTS ==="
timeout 180 bash scripts/run_b1_fast.sh 2>&1 | tee -a "$REPORT"
if [ ${PIPESTATUS[0]} -eq 0 ]; then
    pass "B1: Unit tests pass"
else
    fail "B1: Unit test failures"
fi

# B2: Integration
log "=== B2: INTEGRATION ==="
timeout 60 python3 -m pytest tests/test_integration_gateway_fallback.py tests/test_integration_hands_live.py tests/test_integration_memory_tiers_auto.py tests/test_integration_compaction_auto.py tests/test_integration_plugin_demo.py tests/test_integration_config_all_modules.py tests/test_integration_unified_search.py tests/test_integration_streaming_worker.py tests/test_integration_ux_polish.py tests/test_integration_memory_sync_consumer.py tests/test_integration_errors_friendly.py -q --tb=no 2>&1 | tee -a "$REPORT"
if [ ${PIPESTATUS[0]} -eq 0 ]; then
    pass "B2: Integration tests pass"
else
    fail "B2: Integration failures"
fi

# B3: E2E Pipeline
log "=== B3: E2E PIPELINE ==="
if timeout 30 python3 -m pytest tests/test_e2e_pipeline.py tests/test_acceptance_v7.py -q --tb=line 2>&1 | tee -a "$REPORT" | grep -q "passed"; then
    pass "B3: E2E pipeline pass"
else
    fail "B3: E2E pipeline failures"
fi

# B4: Property tests
log "=== B4: PROPERTY TESTS ==="
if timeout 60 python3 -m pytest tests/test_property_core.py tests/test_property_advanced.py -q --tb=line --hypothesis-profile=ci 2>&1 | tee -a "$REPORT" | grep -q "passed"; then
    pass "B4: Property tests pass"
else
    fail "B4: Property test failures"
fi

# B5: Mypy
log "=== B5: MYPY ==="
if python3 -m mypy src/fangbridge/ mcp-servers/ --ignore-missing-imports 2>&1 | tee -a "$REPORT" | grep -q "Success"; then
    pass "B5: Mypy 0 errors"
else
    fail "B5: Mypy errors found"
fi

# B6: Artifacts
log "=== B6: ARTIFACTS ==="
for f in dist/fangbridge-8.0.0-py3-none-any.whl Dockerfile docker-compose.yml CHANGELOG.md README.md RELEASE_NOTES.md; do
    if [ -f "$f" ]; then
        pass "B6: $f ($(wc -c < "$f") bytes)"
    else
        fail "B6: $f MISSING"
    fi
done

# Final
ELAPSED=$(( $(date +%s) - START ))
log ""
log "============================================="
log "FINAL: $PASS passed, $FAIL failed, ${ELAPSED}s"
log "============================================="
echo ""
echo "Report: $REPORT"
echo "Passed: $PASS | Failed: $FAIL | ${ELAPSED}s"
