#!/bin/bash
cd ~/.deepseek
python3 -m coverage run --source=src/fangbridge -m pytest \
  tests/test_coverage_push.py \
  tests/test_embedding_coverage.py \
  tests/test_memory_coverage.py \
  tests/test_property_math.py \
  tests/test_gateway.py \
  tests/test_router_async.py \
  tests/test_autonomy.py \
  tests/test_config.py \
  tests/test_logging.py \
  tests/test_work_dispatcher.py \
  tests/test_system_ops.py \
  tests/test_semantic_cache.py tests/test_memory_tiers.py tests/test_compaction.py tests/test_memory_sync.py tests/test_plugin_manager.py \
  -q --tb=no
python3 -m coverage report -m
