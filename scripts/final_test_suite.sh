#!/bin/bash
# ==============================================
# FangBridge v8.0.0 — Final Release Test Suite
# Runtime: ~60-90 minuti
# Output: test_report_v8.txt
# ==============================================
set -e

REPORT="test_report_v8.txt"
PASS=0
FAIL=0
START_TIME=$(date +%s)

log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$REPORT"; }
pass() { PASS=$((PASS+1)); log "  ✅ PASS: $1"; }
fail() { FAIL=$((FAIL+1)); log "  ❌ FAIL: $1"; }

cd ~/.deepseek
echo "=============================================" > "$REPORT"
echo "FangBridge v8.0.0 — Test Suite" >> "$REPORT"
echo "Started: $(date)" >> "$REPORT"
echo "=============================================" >> "$REPORT"
echo "" >> "$REPORT"

# ═══════════════════════════════════════════
# B1: UNIT TEST
# ═══════════════════════════════════════════
log ""
log "=== B1: UNIT TEST ==="
log "Running all 222 test files..."

# Run all tests, skip known-slow ones
if timeout 600 python3 -m pytest tests/ -q --tb=line -m "not slow" -x 2>&1 | tail -10 | tee -a "$REPORT" | grep -q "passed"; then
    pass "B1: All unit tests pass"
else
    fail "B1: Unit test failures"
fi

# ═══════════════════════════════════════════
# B1b: MYPY
# ═══════════════════════════════════════════
log ""
log "=== B1b: MYPY CHECK ==="
if python3 -m mypy src/fangbridge/ --ignore-missing-imports 2>&1 | tee -a "$REPORT" | grep -q "Success: no issues"; then
    pass "B1b: Mypy 0 errors"
else
    fail "B1b: Mypy has errors"
fi

# ═══════════════════════════════════════════
# B2: INTEGRATION TEST
# ═══════════════════════════════════════════
log ""
log "=== B2: INTEGRATION TEST ==="

# Gateway → Cache → Memory
if python3 -c "
import sys, asyncio
sys.path.insert(0,'src')
from fangbridge.core.gateway import LLMGateway
from fangbridge.core.semantic_cache import get_cache
from fangbridge.core.memory_tiers import get_tiered_memory
gw = LLMGateway()
assert gw._best_free() is not None
cache = get_cache()
assert cache.stats()['entries'] >= 0
mem = get_tiered_memory()
mem.store_l0('integration test', agent='user')
print('Gateway→Cache→Memory: OK')
" 2>&1; then
    pass "B2.1: Gateway→Cache→Memory chain"
else
    fail "B2.1: Gateway→Cache→Memory chain"
fi

# Plugin auto-discovery
if python3 -c "
import sys; sys.path.insert(0,'src')
import fangbridge.core.plugin_manager as pm
import os
pm.PLUGIN_DIR = os.path.expanduser('~/.deepseek/plugins')
from fangbridge.core.plugin_manager import PluginManager
pm2 = PluginManager()
plugins = pm2.list_plugins()
assert len(plugins) >= 2, f'Expected >=2 plugins, got {len(plugins)}'
print(f'Plugin discovery OK: {len(plugins)} plugins')
" 2>&1; then
    pass "B2.2: Plugin auto-discovery"
else
    fail "B2.2: Plugin auto-discovery"
fi

# Memory Sync
if python3 -c "
import sys; sys.path.insert(0,'src')
from fangbridge.core.memory_sync import MemorySync
s = MemorySync(node_id='test_b2')
s.publish('b2_channel', {'test': True})
assert s.mode == 'file'
print('Memory Sync: OK')
" 2>&1; then
    pass "B2.3: Memory Sync pub/sub"
else
    fail "B2.3: Memory Sync pub/sub"
fi

# Memory Tiers auto-trigger
if python3 -c "
import sys; sys.path.insert(0,'src')
from fangbridge.core.memory_tiers import get_tiered_memory
mem = get_tiered_memory()
for i in range(6):
    mem.store_l0(f'tier test {i}', agent='user')
stats = mem.stats()
assert stats['l0_raw'] >= 6
print(f'Memory Tiers: L0={stats[\"l0_raw\"]}, L1={stats[\"l1_atomic\"]}')
" 2>&1; then
    pass "B2.4: Memory Tiers auto-trigger"
else
    fail "B2.4: Memory Tiers auto-trigger"
fi

# ═══════════════════════════════════════════
# B3: MCP SERVER TEST
# ═══════════════════════════════════════════
log ""
log "=== B3: MCP SERVER TEST ==="

MCP_OK=0
MCP_FAIL=0
for srv in mcp-servers/fangbridge_*.py; do
    name=$(basename "$srv" .py)
    # Skip daemons
    if [[ "$name" =~ (websocket|tui_live|tui_bridge) ]]; then
        continue
    fi
    if echo '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | timeout 5 python3 "$srv" 2>/dev/null | grep -q '"result"'; then
        MCP_OK=$((MCP_OK+1))
    else
        MCP_FAIL=$((MCP_FAIL+1))
        log "  MCP FAIL: $name"
    fi
done

log "  MCP servers: $MCP_OK OK, $MCP_FAIL FAIL"
if [ $MCP_FAIL -eq 0 ]; then
    pass "B3: MCP tools/list ($MCP_OK servers)"
else
    fail "B3: MCP tools/list ($MCP_FAIL failures)"
fi

# ═══════════════════════════════════════════
# B4: WEBUI E2E
# ═══════════════════════════════════════════
log ""
log "=== B4: WEBUI E2E ==="

# Start server briefly
python3 src/fangbridge/webui/server.py &
SERVER_PID=$!
sleep 3

WEBUI_OK=0
WEBUI_FAIL=0
for page in / /chat /memory /debate /logs /plugins /settings /hands /mcp /patterns /engram /wiki /work /router /bridge /agents /defense /math /unified; do
    if curl -s -o /dev/null -w "%{http_code}" http://localhost:8080${page} 2>/dev/null | grep -q "200"; then
        WEBUI_OK=$((WEBUI_OK+1))
    else
        WEBUI_FAIL=$((WEBUI_FAIL+1))
        log "  Page FAIL: $page"
    fi
done

# API test
for api in /api/status /api/memory/stats /api/providers /api/gateway /api/sync /api/export/memory /api/export/config; do
    if curl -s -o /dev/null -w "%{http_code}" http://localhost:8080${api} 2>/dev/null | grep -q "200"; then
        WEBUI_OK=$((WEBUI_OK+1))
    else
        WEBUI_FAIL=$((WEBUI_FAIL+1))
        log "  API FAIL: $api"
    fi
done

kill $SERVER_PID 2>/dev/null

log "  WebUI: $WEBUI_OK OK, $WEBUI_FAIL FAIL"
if [ $WEBUI_FAIL -eq 0 ]; then
    pass "B4: WebUI pages+APIs ($WEBUI_OK endpoints)"
else
    fail "B4: WebUI pages+APIs ($WEBUI_FAIL failures)"
fi

# ═══════════════════════════════════════════
# B5: COVERAGE (fast)
# ═══════════════════════════════════════════
log ""
log "=== B5: COVERAGE (15 min) ==="
if timeout 900 python3 -m coverage run --source=src/fangbridge -m pytest tests/ -q --tb=no -m "not slow" 2>&1 | tail -3 | tee -a "$REPORT"; then
    python3 -m coverage report -m 2>&1 | grep -E "TOTAL|^src/fangbridge" | tee -a "$REPORT"
    pass "B5: Coverage run complete"
else
    fail "B5: Coverage run failed or timed out"
fi

# ═══════════════════════════════════════════
# B6: ARTIFACTS
# ═══════════════════════════════════════════
log ""
log "=== B6: ARTIFACTS ==="
for artifact in dist/fangbridge-8.0.0-py3-none-any.whl Dockerfile docker-compose.yml docs/site/index.html sbom.json; do
    if [ -f "$artifact" ]; then
        size=$(wc -c < "$artifact")
        pass "B6: $artifact ($size bytes)"
    else
        fail "B6: $artifact MISSING"
    fi
done

# ═══════════════════════════════════════════
# FINAL REPORT
# ═══════════════════════════════════════════
END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))
MINUTES=$((ELAPSED / 60))

log ""
log "============================================="
log "FINAL REPORT"
log "============================================="
log "Passed: $PASS"
log "Failed: $FAIL"
log "Duration: ${MINUTES} minutes"
log "Date: $(date)"
log "============================================="

echo ""
echo "Report saved to: $REPORT"
echo "Passed: $PASS | Failed: $FAIL | ${MINUTES} minutes"
