import json
from pathlib import Path

import pytest

from fangbridge import monty_sandbox as m
from fangbridge.external_tools_shadow import GuardError

ROOT = Path(__file__).resolve().parents[1]


def test_secret_and_browser_guards():
    with pytest.raises(GuardError):
        m.run_code("1", data_class="secret", operator_ok=True)
    with pytest.raises(GuardError):
        m.run_code("1", data_class="internal", operator_ok=True, browser=True)
    with pytest.raises(GuardError):
        m.run_code("x" * (m.CODE_CAP + 1), operator_ok=True)


def test_run_requires_operator_ok():
    assert m.run_code("1+1")["blocked"]


def test_runner_no_mounts_no_host_classes():
    assert "MountDir" not in m.RUNNER
    assert "ClassInstance" not in m.RUNNER
    assert "fetch_text" in m.RUNNER
    assert m.status()["network_in_sandbox"] is False
    assert m.status()["browser_use_direct_run"] == "blocked"


def test_reverse_quarantine_blocked():
    cfg = json.loads((ROOT / "config/reverse-skill-quarantine.json")
                     .read_text())
    assert cfg["state"] == "blocked" and cfg["installed"] is False
    assert any("SECRET" in g for g in cfg["gate"])


@pytest.mark.skipif(not m.VENV_PY.exists(), reason="monty venv opt-in assente")
def test_live_probe_escapes_blocked():
    r = m.probe()
    assert r["compute_ok"] and r["all_escapes_blocked"]


@pytest.mark.skipif(not m.VENV_PY.exists(), reason="monty venv opt-in assente")
def test_live_compute_and_timeout():
    assert m.run_code("sum(range(10))", operator_ok=True)["ok"]
    r = m.run_code("while True: pass", operator_ok=True, timeout=2)
    assert not r["ok"]
