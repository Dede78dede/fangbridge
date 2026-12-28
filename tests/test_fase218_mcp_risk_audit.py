import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.capability_passport import egress_decision
from fangbridge.lane_allocator import classify, load_config
from fangbridge.lazy_executor import ALLOWLIST, PROTECTED_POLICY_PATHS, admission

CFG = load_config(ROOT)


def test_risk_map_complete_and_ratchet():
    data = json.loads((ROOT / "config/mcp-risk-map.json")
                      .read_text(encoding="utf-8"))
    tracked = subprocess.run(
        ["git", "ls-files", "mcp-servers/*.py"], cwd=ROOT,
        capture_output=True, text=True, check=True, timeout=60)
    modules = sorted(Path(line).name
                     for line in tracked.stdout.splitlines() if line)
    assert sorted(data["modules"]) == modules
    assert data["counts"]["total"] == len(modules)
    assert sum(data["counts"]["risk"].values()) == len(modules)
    assert data["counts"]["risk"]["system"] > 0
    assert data["ruff_baseline"]["E722"] >= 0
    assert data["ruff_baseline"]["S602"] >= 0
    for name, entry in data["modules"].items():
        if entry["risk"] == "system":
            assert "mai live/default" in entry["gate"], name
    r = subprocess.run([sys.executable,
                        str(ROOT / "scripts/fang-mcp-risk-map"), "check"],
                       capture_output=True, text=True, check=True,
                       timeout=120)
    assert json.loads(r.stdout)["ok"] is True


def test_executor_negative_admission():
    unknown = admission("capability-inventata-xyz", root=ROOT)
    assert unknown["decision"] == "deny"
    blocked = admission("serena-readonly", root=ROOT)
    assert blocked["decision"] == "deny"
    # INTERNAL/SECRET mai free/web: provider free negati in entrambe
    for dc in ("internal", "secret"):
        step = admission("inferway-provider", data_class=dc, root=ROOT)
        assert step["decision"] == "deny", (dc, step)
    assert PROTECTED_POLICY_PATHS
    assert all(isinstance(v, list) and v and all(
        isinstance(x, str) for x in v) for v in ALLOWLIST.values())


def test_lane_allocator_never_free_internal_secret():
    internal = classify(
        "analizza codice interno progetto e quale tool occasionale usare",
        data_class="internal", config=CFG)
    assert internal["lane"] != "free_public"
    assert internal["provider"] is None
    secret = classify("usa la chiave segreta per chiamare il provider",
                      data_class="secret", config=CFG)
    assert secret["lane"] == "blocked_secret"
    assert secret["provider"] is None and secret["promoted"] is False
    # critical zero-pay: nessun fallback pay silenzioso
    crit = classify("decisione critica architettura produzione irreversibile "
                    "con analisi completa e rischi dettagliati del sistema",
                    data_class="internal", zero_pay=True, config=CFG)
    assert crit["lane"] != "pay_critical"


def test_passport_egress_secret_internal_deny():
    for dest in ("inferway-api", "baseten-model-apis", "web"):
        out = egress_decision("inferway-provider", "secret", dest, "explore")
        assert out["allowed"] is False, dest
    out = egress_decision("inferway-provider", "internal",
                          "inferway-api", "explore")
    assert out["allowed"] is False
