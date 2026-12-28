from fangbridge.external_outcome import (CRAWL_DATASET,
    RUNTIME_GET_ALLOWLIST, score_crawl, summarize)
from fangbridge.external_tools_shadow import validate_public_url
import pytest
from fangbridge.external_tools_shadow import GuardError

def test_dataset_public_https():
    assert len(CRAWL_DATASET) == 10
    for url, kw in CRAWL_DATASET:
        assert validate_public_url(url) == url and kw

def test_rubric():
    assert score_crawl(True, 900, "6174 x", "6174") == 1.0
    assert score_crawl(True, 10, "altro", "6174") == 0.5
    assert score_crawl(False, 0, "", "6174") == 0.0

def test_runtime_allowlist_get_only():
    assert RUNTIME_GET_ALLOWLIST == ("/health", "/v1/usage")

def test_summarize_no_promotion():
    pairs = [{"control": {"success": True, "quality": 1.0,
                           "latency_ms": 10, "pss_peak_mb": 0},
              "treatment": {"success": True, "quality": 1.0,
                            "latency_ms": 99, "pss_peak_mb": 500}}]
    s = summarize(pairs)
    assert s["promoted"] is False and s["critical"] == 0
