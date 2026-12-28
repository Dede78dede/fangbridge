"""Fase167 Wolfram/AXLE/SymPy governati: admission, mock, ostili."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("FANGBRIDGE_MATH_CACHE",
                      "/tmp/fase167-test-cache.json")

from fangbridge.math_formal import (admission, axle_call, parse_math,
                                    sympy_op, sympy_run, wolfram_query)


def test_admission_public_only_remote():
    assert admission("wolfram", "public", action="alpha")["decision"] \
        == "admit"
    assert admission("wolfram", "internal", action="alpha")["decision"] \
        == "deny"
    assert admission("axle", "secret", action="check")["decision"] \
        == "deny"
    assert admission("sympy", "internal", action="simplify")["decision"] \
        == "admit"
    assert admission("sympy", "secret", action="simplify")["decision"] \
        == "deny"
    # evaluator solo con approvazione operator
    assert admission("wolfram", "public",
                     action="evaluator")["decision"] == "deny"
    assert admission("wolfram", "public", action="evaluator",
                     operator_ok=True)["decision"] == "admit"
    assert admission("wolfram", "public",
                     action="alpha")["quota"] == "UNKNOWN"


def _wolfram_transport(url, payload, headers, timeout):
    method = payload.get("method")
    if method == "initialize":
        return 200, {"mcp-session-id": "s1"}, "{}"
    if method == "notifications/initialized":
        return 202, {}, ""
    return 200, {}, json.dumps({"result": {"content": [
        {"type": "text", "text": "integral x^2 dx = x^3/3"}]}})


def test_wolfram_mock_and_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("FANGBRIDGE_MATH_CACHE",
                       str(tmp_path / "cache.json"))
    out = wolfram_query("alpha", "integrate x^2 dx",
                        transport=_wolfram_transport)
    assert out["ok"] and "x^3/3" in out["result"]
    assert out["quota"] == "UNKNOWN" and not out["cached"]
    again = wolfram_query("alpha", "integrate x^2 dx",
                          transport=_wolfram_transport)
    assert again["ok"] and again["cached"]
    denied = wolfram_query("evaluator", "1+1",
                           transport=_wolfram_transport)
    assert not denied["ok"] and "operator" in denied["error"]


def test_axle_blocked_without_key_and_share_url(tmp_path):
    out = axle_call("check", {"content": "theorem t : 1 = 1 := rfl"},
                    secrets_path=tmp_path / "assente.env")
    assert not out["ok"] and out["blocked"]
    assert "AXLE_API_KEY" in out["error"]
    out = axle_call("check", {"content": "x", "share_url": True},
                    secrets_path=tmp_path / "assente.env")
    assert not out["ok"] and "share_url" in out["error"]


def test_axle_mock_with_key(tmp_path):
    secrets = tmp_path / "secrets.env"
    secrets.write_text("AXLE_API_KEY=fake-test-only\n")
    seen = {}

    def transport(url, payload, headers, timeout):
        seen["url"] = url
        seen["auth"] = headers.get("Authorization", "")
        seen["payload"] = payload
        return 200, {}, json.dumps(
            {"okay": True, "failed_declarations": [],
             "share_url": "https://example.invalid/x"})

    out = axle_call("verify_proof",
                    {"formal_statement": "theorem t : 1 = 1 := sorry",
                     "content": "theorem t : 1 = 1 := rfl"},
                    transport=transport, secrets_path=secrets)
    assert out["ok"] and out["failed_declarations"] == []
    assert seen["url"].endswith("/api/v1/verify_proof")
    assert seen["auth"].startswith("Bearer ")
    assert "share_url" not in out["result"]
    assert "fake-test-only" not in json.dumps(out)


def test_sympy_ops():
    assert sympy_op("simplify", "sin(x)**2+cos(x)**2")["result"] == "1"
    assert sympy_op("factor", "x**2-1")["result"] == "(x - 1)*(x + 1)"
    assert sympy_op("diff", "x**3")["result"] == "3*x**2"
    assert "x**3/3" in sympy_op("integrate", "x**2")["result"]
    assert sympy_op("solve", "x**2-4")["result"] == "[-2, 2]"
    assert sympy_op("limit", "sin(x)/x")["result"] == "1"
    assert "x" in sympy_op("series", "exp(x)", order=4)["result"]


def test_sympy_hostile_payloads():
    hostile = [
        "__import__('os').system('id')", "os.system('id')",
        "eval('1+1')", "x.__class__", "[1,2][0]", "lambda x: x",
        "open('/etc/passwd').read()", "factorial(100000)",
        "2**100000", "9**9**9", "x if x else y", "{1:2}",
        "sin(x, y)", "unknown_func(x)", "x; import os",
    ]
    for expr in hostile:
        try:
            parse_math(expr)
        except Exception:
            continue
        raise AssertionError(f"payload ostile accettato: {expr}")


def test_sympy_run_bounded_subprocess():
    out = sympy_run("simplify", "(x+1)**2-(x**2+2*x+1)",
                    data_class="internal")
    assert out["ok"] and out["result"] == "0"
    assert out["child_maxrss_mb"] < 512
    denied = sympy_run("simplify", "x", data_class="secret")
    assert not denied["ok"]


def test_catalog_component_cohesion():
    catalog = json.loads((ROOT / "config/tool-catalog.json")
                         .read_text(encoding="utf-8"))
    entries = {e["id"]: e for e in catalog["entries"]}
    assert entries["wolfram-public"]["state"] == "opt_in"
    assert entries["wolfram-public"]["data_classes"] == ["public"]
    assert entries["axle-lean"]["state"] == "shadow"
    assert entries["axle-lean"]["data_classes"] == ["public"]
    assert entries["sympy-local"]["state"] == "shadow"
    assert "internal" in entries["sympy-local"]["data_classes"]
    for entry_id in ("wolfram-public", "axle-lean", "sympy-local"):
        assert entries[entry_id]["doc"] in ("docs/167-wolfram-axle-sympy.md", "docs/188-axle-eval-live-shadow.md")
    comps = {c["id"]: c for c in json.loads(
        (ROOT / "config/component-state.json")
        .read_text(encoding="utf-8"))["components"]}
    assert comps["math-formal"]["state"] == "shadow"
    from fangbridge.lazy_integration import partition, reconciliation
    part = partition(ROOT)
    assert part["sum_ok"] and part["catalog_entries"] == len(entries)
    assert reconciliation(ROOT)["unmapped"] == []
