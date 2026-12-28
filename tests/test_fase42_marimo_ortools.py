"""Fase 42: marimo notebook .py Kaprekar + OR-Tools CP-SAT opt-in.

marimo e OR-Tools assenti su local-host (wheel 38,6/29,8 MB + dipendenze
pesanti su RAM 3,4 GiB): artefatti stdlib verificabili, backend
assente dichiarato, mai falso ottimo/verifica. Stdlib-only.
"""
from __future__ import annotations

import ast
import itertools
import json
import pathlib
import random
import subprocess
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "mcp-servers"))
from fangbridge.utils import discrete_opt  # noqa: E402


def _brute(items, capacity):
    best = 0
    for r in range(len(items) + 1):
        for combo in itertools.combinations(items, r):
            if sum(i["weight"] for i in combo) <= capacity:
                best = max(best, sum(i["value"] for i in combo))
    return best


def test_stdlib_optimal_matches_brute_force_seeded():
    rng = random.Random(42)
    for _ in range(30):
        items = [{"name": f"i{k}", "weight": rng.randint(0, 20),
                  "value": rng.randint(0, 30)} for k in range(14)]
        capacity = rng.randint(0, 60)
        out = discrete_opt.optimize(items, capacity, solver="stdlib")
        assert out["status"] == "optimal" and out["optimal"] is True
        assert out["objective"] == _brute(items, capacity)
        assert out["gap_abs"] == 0.0 and out["bound"] == out["objective"]
        chosen = [i for i in items if i["name"] in out["selected"]]
        assert sum(i["weight"] for i in chosen) == out["total_weight"]
        assert out["total_weight"] <= capacity
        assert sum(i["value"] for i in chosen) == out["objective"]


def test_node_limit_declares_gap_never_optimal():
    rng = random.Random(7)
    items = [{"name": f"i{k}", "weight": rng.randint(5, 50),
              "value": rng.randint(5, 50)} for k in range(40)]
    out = discrete_opt.optimize(items, 200, solver="stdlib", max_nodes=1)
    assert out["status"] == "feasible_node_limit"
    assert out["optimal"] is False
    assert out["bound"] >= out["objective"]
    assert out["gap_abs"] == pytest.approx(out["bound"] - out["objective"])
    assert out["epistemic_status"] == "feasible_with_declared_gap"


def test_validation_bounds():
    good = [{"name": "a", "weight": 1, "value": 1}]
    for bad_items, cap, kw in [
            ([], 1, {}), (good, -1, {}), (good, 1, {"timeout_s": 0}),
            (good, 1, {"timeout_s": 999}), (good, 1, {"solver": "x"}),
            ([{"name": "a", "weight": True, "value": 1}], 1, {}),
            ([{"name": "a", "weight": 1, "value": 1},
              {"name": "a", "weight": 1, "value": 2}], 2, {}),
            ([{"name": f"i{k}", "weight": 1, "value": 1}
              for k in range(65)], 10, {"solver": "stdlib"})]:
        with pytest.raises(ValueError):
            discrete_opt.optimize(bad_items, cap, **kw)


def test_cpsat_absent_is_honest_and_auto_falls_back_declared():
    if discrete_opt.ortools_available():
        pytest.skip("ortools presente: percorso assente non applicabile")
    items = [{"name": "a", "weight": 3, "value": 10},
             {"name": "b", "weight": 4, "value": 12}]
    out = discrete_opt.optimize(items, 4, solver="cpsat")
    assert out["error"] == "backend_unavailable"
    assert out["epistemic_status"] == "unverified_backend_absent"
    auto = discrete_opt.optimize(items, 4, solver="auto")
    assert auto["backend"] == "stdlib" and auto["objective"] == 12
    st = discrete_opt.status()
    assert st["cpsat_backend"] == "absent_opt_in"


def test_cpsat_path_via_fake_module(monkeypatch):  # noqa: C901 mock API
    """Mapping CP-SAT (status/bound/workers=1) verificato via mock."""
    captured = {}

    class FakeExpr:
        def __add__(self, other):
            return self

        __radd__ = __add__

        def __le__(self, other):
            return self

    class FakeVar(FakeExpr):
        def __init__(self, name):
            self.name = name

        def __mul__(self, other):
            return FakeExpr()

        __rmul__ = __mul__

    class FakeModel:
        def NewBoolVar(self, name):  # noqa: N802 nome API OR-Tools
            return FakeVar(name)

        def Add(self, _expr):  # noqa: N802 nome API OR-Tools
            pass

        def Maximize(self, _expr):  # noqa: N802 nome API OR-Tools
            pass

    class FakeParams:
        pass

    class FakeSolver:
        def __init__(self):
            self.parameters = FakeParams()

        def Solve(self, _model):  # noqa: N802 nome API OR-Tools
            captured["workers"] = self.parameters.num_search_workers
            captured["timeout"] = self.parameters.max_time_in_seconds
            return 4  # OPTIMAL

        def Value(self, var):  # noqa: N802 nome API OR-Tools
            return var.name in ("x_0", "x_1")

        def ObjectiveValue(self):  # noqa: N802 nome API OR-Tools
            return 22.0

        def BestObjectiveBound(self):  # noqa: N802 nome API OR-Tools
            return 22.0

    cp_model = types.SimpleNamespace(
        CpModel=FakeModel, CpSolver=FakeSolver,
        OPTIMAL=4, FEASIBLE=2, INFEASIBLE=3, MODEL_INVALID=1)
    ortools = types.ModuleType("ortools")
    sat = types.ModuleType("ortools.sat")
    python = types.ModuleType("ortools.sat.python")
    python.cp_model = cp_model
    monkeypatch.setitem(sys.modules, "ortools", ortools)
    monkeypatch.setitem(sys.modules, "ortools.sat", sat)
    monkeypatch.setitem(sys.modules, "ortools.sat.python", python)
    monkeypatch.setattr(discrete_opt, "ortools_available", lambda: True)
    items = [{"name": "a", "weight": 3, "value": 10},
             {"name": "b", "weight": 4, "value": 12},
             {"name": "c", "weight": 5, "value": 13}]
    out = discrete_opt.optimize(items, 7, timeout_s=2.5, solver="cpsat")
    assert out["backend"] == "cpsat" and out["status"] == "optimal"
    assert out["selected"] == ["a", "b"] and out["gap_abs"] == 0.0
    assert captured == {"workers": 1, "timeout": 2.5}


def test_notebook_marimo_structure_and_stdlib_fallback():
    path = ROOT / "notebooks" / "kaprekar_marimo.py"
    tree = ast.parse(path.read_text())
    cells = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
             and any(isinstance(d, ast.Attribute) and d.attr == "cell"
                     for d in n.decorator_list)]
    assert len(cells) >= 4  # parametri, core, orbita, classificazione
    imports = {a.name.split(".")[0] for n in ast.walk(tree)
               if isinstance(n, ast.Import) for a in n.names}
    assert imports <= {"marimo", "os", "sys", "inspect"}
    out = subprocess.run([sys.executable, str(path), "4", "3524"],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert "6174" in out.stdout and "9990/10000" in out.stdout
    assert "passi massimi" in out.stdout and "7" in out.stdout
    if not discrete_opt.ortools_available():
        pass  # marimo assenza dichiarata sotto, indipendente da ortools
    try:
        import marimo  # noqa: F401
    except ImportError:
        assert "fallback stdlib" in out.stdout


def test_mcp_server_and_cli():
    import fangbridge_ortools as server

    assert [t[0] for t in server.TOOLS] == ["ortools_status",
                                             "discrete_optimize"]
    out = server.handler("discrete_optimize", {
        "items": [{"name": "a", "weight": 3, "value": 10},
                  {"name": "b", "weight": 4, "value": 12}],
        "capacity": 7})
    assert out["objective"] == 22 and out["status"] == "optimal"
    bad = server.handler("discrete_optimize", {"items": [], "capacity": 1})
    assert bad["error"] == "invalid_input"
    cli = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "fang-discrete-opt"),
         "--status"], capture_output=True, text=True, timeout=30)
    assert cli.returncode == 0
    assert json.loads(cli.stdout)["schema"] == "fangbridge.discrete-opt/1"


def test_pyproject_opt_in_extras_and_no_runtime_dep():
    text = (ROOT / "pyproject.toml").read_text()
    assert 'notebook = [' in text and '"marimo>=' in text
    assert 'ortools = [' in text and '"ortools>=' in text
    runtime = text.split("[project.optional-dependencies]")[0]
    assert "marimo" not in runtime and "ortools" not in runtime


def test_profile_catalog_trigger_coherence():
    # Profilo/catalogo runtime gitignored: su local-host coerenti, CI salta.
    profile_path = ROOT / "mcp-profiles" / "matematica.json"
    catalog_path = ROOT / "mcp-catalog.json"
    if profile_path.exists() and catalog_path.exists():
        profile = json.loads(profile_path.read_text())
        entry = profile["servers"]["fangbridge-ortools"]
        assert entry["_profile"] == "matematica"
        assert entry["_status"] == "experimental"
        assert entry["env"] == {}
        catalog = json.loads(catalog_path.read_text())
        cat = catalog["servers"]["fangbridge-ortools"]
        assert cat["disabled"] is True and cat["_profile"] == "matematica"
    trigger = (ROOT / "docs" / "TRIGGER-META-ROUTER.md").read_text()
    assert "ortools_status" in trigger and "discrete_optimize" in trigger
    registro = (ROOT / "docs" / "REGISTRO-SCARTI.md").read_text()
    assert "Fase 42" in registro and "marimo" in registro
