"""Fase245 Browser Use/Crawl4AI/Stirling opt-in shadow gated."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge import external_tools_shadow as ext  # noqa: E402


def test_url_guard_public_only():
    assert ext.validate_public_url("https://example.com/x")
    for bad in ("http://example.com/", "https://127.0.0.1/",
                "https://192.0.2.1/", "https://user:pw@example.com/",
                "https://example.com:8443/", "https://host.local/",
                "file:///etc/passwd"):
        with pytest.raises(ext.GuardError):
            ext.validate_public_url(bad)
    assert ext.validate_public_url("http://127.0.0.1:9/x",
                                   allow_local=True)


def test_data_class_gates():
    ext.guard_data_class("crawl4ai-shadow", "public")
    ext.guard_data_class("stirling-pdf-shadow", "internal")
    for tool, dc in (("browser-use-shadow", "internal"),
                     ("crawl4ai-shadow", "internal"),
                     ("stirling-pdf-shadow", "secret"),
                     ("browser-use-shadow", "secret")):
        with pytest.raises(ext.GuardError):
            ext.guard_data_class(tool, dc)


def test_status_plan_shadow_no_resident():
    s = ext.status()
    assert s["state"] == "shadow" and s["resident"] is False
    assert set(s["tools"]) == {"browser-use-shadow", "crawl4ai-shadow",
                               "stirling-pdf-shadow"}
    for tool in s["tools"]:
        p = ext.plan(tool, "internal" if tool.startswith("stirling")
                     else "public")
        assert p["state"] == "shadow" and "gate operator" in p["promotion"]
        assert p["fallback"]


def test_browser_use_run_blocked_sandbox():
    r = ext.run_browser_use("task pubblico", "public", operator_ok=True)
    assert r["status"] == "blocked"
    assert "sandbox" in r["detail"]
    assert "task pubblico" not in json.dumps(r)


def test_synthetic_pdf_and_pss_and_bounded():
    pdf = ext.synthetic_pdf()
    assert pdf.startswith(b"%PDF-") and b"%%EOF" in pdf
    assert ext.pss_tree_mb(1) >= 0
    r = ext.run_bounded([sys.executable, "-c", "print('ok')"], timeout=30)
    assert r["exit_code"] == 0 and r["stdout"].strip() == "ok"
    assert r["pss_peak_mb"] > 0


def test_catalog_component_passport_registro():
    cat = json.loads((ROOT / "config/tool-catalog.json").read_text())
    by_id = {e["id"]: e for e in cat["entries"]}
    for tid in ("browser-use-shadow", "crawl4ai-shadow",
                "stirling-pdf-shadow"):
        assert by_id[tid]["state"] == "shadow"
        # Fase261: browser-use doc moves to the sandbox closure doc.
        expected_doc = ("docs/261-browseruse-sandbox-syncthing.md"
                        if tid == "browser-use-shadow"
                        else "docs/245-external-tools-shadow.md")
        assert by_id[tid]["doc"] == expected_doc
        assert "secret" not in by_id[tid]["data_classes"]
    assert by_id["browser-use-shadow"]["data_classes"] == ["public"]
    assert by_id["crawl4ai-shadow"]["data_classes"] == ["public"]
    comp = json.loads((ROOT / "config/component-state.json").read_text())
    states = {c["id"]: c["state"] for c in comp["components"]}
    for tid in ("browser-use-shadow", "crawl4ai-shadow",
                "stirling-pdf-shadow"):
        assert states[tid] == "shadow"
    pas = json.loads(
        (ROOT / "config/capability-passports.json").read_text())
    pids = {p["id"] for p in pas["passports"]}
    assert {"browser-use-shadow", "crawl4ai-shadow",
            "stirling-pdf-shadow"} <= pids
    pins = json.loads((ROOT / "config/p1-pins.json").read_text())
    for key in ("browser-use", "crawl4ai", "stirling-pdf"):
        assert pins[key]["status"] == "shadow"
        assert pins[key]["sha256"]
    reg = (ROOT / "docs/REGISTRO-SCARTI.md").read_text()
    for name in ("Dify", "Open WebUI", "OpenHands", "Maxun", "Coolify",
                 "Supabase"):
        assert name in reg
    doc = (ROOT / "docs/245-external-tools-shadow.md").read_text()
    assert "PSS" in doc and "gate operator" in doc
