#!/bin/bash
# B1 FAST: Run only fast unit tests (skip LLM/network/slow)
# Completes in ~2 minutes instead of ~20

echo "=== B1 FAST: Unit Tests (skip slow) ==="
cd ~/.deepseek

# Fast tests only: no LLM calls, no network, no debate, no onnx, no stress
python3 -m pytest \
  tests/test_webui.py \
  tests/test_defense_*.py \
  tests/test_gateway_mock.py \
  tests/test_gateway_more.py \
  tests/test_gateway_push.py \
  tests/test_gateway_85.py \
  tests/test_db.py \
  tests/test_config_loader*.py \
  tests/test_config_85.py \
  tests/test_session*.py \
  tests/test_memory_tiers_more.py \
  tests/test_semantic_cache_more.py \
  tests/test_router*.py \
  tests/test_bridge*.py \
  tests/test_patterns_mock.py \
  tests/test_work*.py \
  tests/test_plugin*.py \
  tests/test_logging*.py \
  tests/test_engram*.py \
  tests/test_system_ops*.py \
  tests/test_math_utils_basic.py \
  tests/test_math_jit_85.py \
  tests/test_mcp_adapter*.py \
  tests/test_pint_units_85.py \
  tests/test_scheduler_85.py \
  tests/test_code_intel_85.py \
  tests/test_textual_tui_85.py \
  tests/test_telegram_bot_85.py \
  tests/test_integration_errors_friendly.py \
  tests/test_integration_gateway_fallback.py \
  tests/test_integration_hands_live.py \
  tests/test_integration_memory_tiers_auto.py \
  tests/test_integration_compaction_auto.py \
  tests/test_integration_memory_sync_consumer.py \
  tests/test_integration_plugin_demo.py \
  tests/test_integration_unified_search.py \
  tests/test_integration_streaming_worker.py \
  tests/test_integration_ux_polish.py \
  tests/test_websocket_daemon.py \
  -q --tb=line 2>&1 | tail -5
