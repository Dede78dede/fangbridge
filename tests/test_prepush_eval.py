import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_core_lite_is_three_and_core_seven():
    lite = json.loads((ROOT / "config/examples/mcp-profiles/core-lite.json").read_text(encoding="utf-8"))["servers"]
    core = json.loads((ROOT / "config/examples/mcp-profiles/core.json").read_text(encoding="utf-8"))["servers"]
    assert set(lite) == {"Engram", "codebase-memory", "fangbridge-contract"}
    assert len(core) == 7 and set(lite) < set(core)


def test_public_mcp_example_matches_core_lite_profile():
    example = json.loads((ROOT / "config/examples/mcp.json").read_text(encoding="utf-8"))
    core_lite = json.loads(
        (ROOT / "config/examples/mcp-profiles/core-lite.json").read_text(encoding="utf-8")
    )
    assert example == core_lite


def test_prepush_eval_shadow_only():
    text = (ROOT / "scripts/fang-prepush-eval").read_text(encoding="utf-8")
    assert "shadow_observation_only" in text
    assert "excluded forever" in text
