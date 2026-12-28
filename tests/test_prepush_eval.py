import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_core_lite_is_three_and_core_seven():
    lite = json.loads((ROOT / "mcp-profiles/core-lite.json").read_text())["servers"]
    core = json.loads((ROOT / "mcp-profiles/core.json").read_text())["servers"]
    assert set(lite) == {"Engram", "codebase-memory", "fangbridge-contract"}
    assert len(core) == 7 and set(lite) < set(core)

def test_runtime_mcp_json_is_core_lite():
    # operator decision: core-lite 3 is real default; core 7 is opt-in profile.
    mcp = ROOT / "mcp.json"
    if not mcp.exists():
        return
    servers = json.loads(mcp.read_text())["servers"]
    assert len(servers) == 3

def test_prepush_eval_shadow_only():
    text = (ROOT / "scripts/fang-prepush-eval").read_text()
    assert "shadow_observation_only" in text
    assert "excluded forever" in text
