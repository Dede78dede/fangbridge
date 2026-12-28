"""Fase222 footprint PSS confini + safe-mode read-only."""
from pathlib import Path

from fangbridge.footprint_safe import (classify_process, pss_kib,
                                       safe_mode_plan, snapshot)

ROOT = Path(__file__).resolve().parents[1]


def test_classify_boundaries():
    assert classify_process("python mcp-servers/engram.py") == "codewhale_core"
    assert classify_process("codewhale tui") == "codewhale_core"
    assert classify_process("python scripts/fang-lane plan") == \
        "fangbridge_resident"
    assert classify_process("python lazy_executor run") == "on_demand"
    assert classify_process("/usr/bin/google-chrome") == "desktop_other"
    assert classify_process("bash") == "other"


def _fake_proc(tmp_path: Path) -> Path:
    proc = tmp_path / "proc"
    for pid, cmd, pss in [(101, "python scripts/fang-lane\0plan", 10240),
                          (102, "codewhale\0tui", 20480),
                          (103, "chrome\0--type=renderer", 51200),
                          (104, "bash\0", 1024)]:
        d = proc / str(pid)
        d.mkdir(parents=True)
        (d / "cmdline").write_bytes(cmd.encode())
        (d / "smaps_rollup").write_text(f"Rss: 99999 kB\nPss: {pss} kB\n")
    (proc / "meminfo").write_text(
        "MemTotal: 3400000 kB\nMemAvailable: 1600000 kB\n"
        "SwapTotal: 2500000 kB\nSwapFree: 2400000 kB\nCached: 900000 kB\n")
    (proc / "pressure").mkdir()
    (proc / "pressure" / "memory").write_text("some avg10=0.00\nfull avg10=0.00\n")
    return proc


def test_snapshot_pss_boundaries(tmp_path):
    proc = _fake_proc(tmp_path)
    assert pss_kib(101, proc) == 10240
    assert pss_kib(999, proc) is None
    snap = snapshot(proc_root=proc)
    assert snap["pss_mib_by_boundary"]["fangbridge_resident"] == 10.0
    assert snap["pss_mib_by_boundary"]["codewhale_core"] == 20.0
    assert snap["pss_mib_by_boundary"]["desktop_other"] == 50.0
    assert "other" not in snap["pss_mib_by_boundary"]
    assert snap["fangbridge_plus_core_mib"] == 30.0
    assert snap["meminfo"]["memavailable_kib"] == 1600000


def test_safe_mode_plan_invariants():
    plan = safe_mode_plan()
    assert plan["mode"] == "read_only_recovery"
    assert plan["mttr_target_s"] == 60
    assert any("SECRET" in i for i in plan["invariants"])
    assert any("executor" in d for d in plan["disabled"])
    assert any("provider" in d for d in plan["disabled"])


def test_cli_and_doc_present():
    assert (ROOT / "scripts" / "fang-footprint").exists()
    doc = ROOT / "docs" / "222-footprint-pss-safe-mode.md"
    assert doc.exists()
    assert "safe" in doc.read_text().lower()
