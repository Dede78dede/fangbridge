"""Fase 32 — SymPy ristretto + Z3 + Hypothesis (profilo matematica).

Gira in tre interpreteri su local-host, ciascuno col suo backend:
- venv fangbridge (pytest+hypothesis, niente sympy/z3): proprieta'
  Kaprekar/parser/config/gate/trigger, simbolico/Z3 skipped;
- python3 di sistema (sympy user site): casi simbolici;
- ~/kaprekar1/.venv (sympy+z3): casi Z3.
Nessun effetto collaterale: trigger/gate letti via AST/subprocess,
config profili/catalogo solo in lettura se presenti.
"""
import ast
import contextlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "mcp-servers"))

import fangbridge_sympy as sympy_server  # noqa: E402
import fangbridge_z3 as z3_server  # noqa: E402
from fang_math_parser import Rejected, parse_constraint, parse_expression  # noqa: E402

HAS_SYMPY = importlib.util.find_spec("sympy") is not None
HAS_Z3 = importlib.util.find_spec("z3") is not None
try:
    from hypothesis import given, settings
    from hypothesis import strategies as st

    HAS_HYPOTHESIS = True
except ImportError:
    HAS_HYPOTHESIS = False


class KaprekarKnown(unittest.TestCase):
    def test_6174_and_repdigit_and_leading_zeros(self):
        out = sympy_server.tool_kaprekar_orbit({"value": "3524", "width": 4})
        self.assertEqual(out["attractor"], ["6174"])
        self.assertEqual(out["attractor_kind"], "fixed_point")
        self.assertLessEqual(out["steps_to_attractor"], 7)
        self.assertEqual(
            sympy_server.tool_kaprekar_orbit({"value": "1111"})["attractor"], ["0000"]
        )
        self.assertEqual(sympy_server.tool_kaprekar_orbit({"value": "0999"})["start"], "0999")
        step = sympy_server.tool_kaprekar_step({"value": "1000", "width": 4})
        self.assertEqual((step["descending"], step["ascending"], step["result"]),
                         ("1000", "0001", "0999"))

    def test_classify_exhaustive_known(self):
        out = sympy_server.tool_kaprekar_classify({"width": 4})
        basins = {tuple(a["values"]): a["basin_size"] for a in out["attractors"]}
        self.assertEqual(basins, {("6174",): 9990, ("0000",): 10})
        self.assertEqual(out["max_steps_to_attractor"], 7)
        out3 = sympy_server.tool_kaprekar_classify({"width": 3})
        basins3 = {tuple(a["values"]): a["basin_size"] for a in out3["attractors"]}
        self.assertEqual(basins3[("495",)], 990)
        self.assertEqual(sum(basins3.values()), 1000)

    def test_classify_memoised_matches_bruteforce_width4(self):
        # Independent oracle: naive orbit per start.
        brute = {}
        for start in range(10000):
            seen, value, steps = {}, start, 0
            while value not in seen:
                seen[value] = steps
                value = sympy_server.kaprekar_step(value, 4)
                steps += 1
            cycle = tuple(sorted(v for v, i in seen.items() if i >= seen[value]))
            brute.setdefault(cycle, [0, 0])
            brute[cycle][0] += 1
            brute[cycle][1] = max(brute[cycle][1], seen[value])
        out = sympy_server.tool_kaprekar_classify({"width": 4})
        got = {tuple(int(v) for v in a["values"]): a["basin_size"]
               for a in out["attractors"]}
        self.assertEqual(got, {k: v[0] for k, v in brute.items()})
        self.assertEqual(out["max_steps_to_attractor"],
                         max(v[1] for v in brute.values()))

    def test_width_bounds_rejected(self):
        for bad in ({"value": "1", "width": 1}, {"value": "12345", "width": 4},
                    {"value": "12a4"}, {"width": 6}):
            fn = (sympy_server.tool_kaprekar_classify if "value" not in bad
                  else sympy_server.tool_kaprekar_orbit)
            with self.assertRaises(Rejected, msg=str(bad)):
                fn(bad)


class ParserAllowlist(unittest.TestCase):
    def test_rejects_code_execution_shapes(self):
        for bad in ["__import__('os')", "x.__class__", "[1,2][0]", "open('f')",
                    "lambda x: x", "x if y else z", "{1:2}", "eval('1')",
                    "x; import os", "().__class__.__bases__", "f'{x}'"]:
            with self.assertRaises(Rejected, msg=bad):
                parse_expression(bad)

    def test_rejects_size_exponent_factorial(self):
        for bad in ["x**100000", "x+" * 400 + "x", "(10**12)**64",
                    "factorial(100000)", "1/0", "1e999", "-" * 100 + "x"]:
            with self.assertRaises(Rejected, msg=bad[:40]):
                parse_expression(bad)

    def test_accepts_allowlist_and_constraints(self):
        parse_expression("(x+y)**2 + sqrt(Abs(z)) + phi*pi - factorial(n)")
        parse_constraint("x*x <= 10")
        for bad in ["x < y < z", "x", "x = 1", "__import__('os') < 1"]:
            with self.assertRaises(Rejected, msg=bad):
                parse_constraint(bad)


@unittest.skipUnless(HAS_SYMPY, "sympy not in this interpreter")
class SymbolicKnown(unittest.TestCase):
    def test_factor_identity_and_domain(self):
        out = sympy_server.tool_sympy_simplify({"expr": "x**2-1"})
        self.assertEqual(out["factored"], "(x - 1)*(x + 1)")
        self.assertEqual(out["epistemic_status"], "derived_symbolic")
        self.assertEqual(sympy_server.tool_sympy_verify(
            {"expr1": "(x+y)**2", "expr2": "x**2+2*x*y+y**2"})["verdict"],
            "identity_proven_by_simplification")
        # sqrt(x**2) is not x generically, is x for positive x.
        self.assertEqual(sympy_server.tool_sympy_verify(
            {"expr1": "sqrt(x**2)", "expr2": "x"})["verdict"], "not_proven")
        self.assertEqual(sympy_server.tool_sympy_verify(
            {"expr1": "sqrt(x**2)", "expr2": "x", "domain": "positive"})["verdict"],
            "identity_proven_by_simplification")

    def test_solve_and_rejection_through_tool(self):
        out = sympy_server.tool_sympy_solve({"equation": "x**2 = 4"})
        self.assertEqual(sorted(out["solutions"]), ["-2", "2"])
        with self.assertRaises(Rejected):
            sympy_server.tool_sympy_simplify({"expr": "__import__('os').getcwd()"})


@unittest.skipUnless(HAS_Z3, "z3 not in this interpreter")
class Z3Known(unittest.TestCase):
    def test_counterexample_and_bounded_unsat(self):
        out = z3_server.tool_z3_counterexample(
            {"lhs": "sqrt(x**2)", "rhs": "x", "domain": "real"})
        # sqrt unsupported? No: sqrt real supported; counterexample x<0.
        self.assertEqual(out["verdict"], "sat")
        self.assertEqual(out["epistemic_status"], "demonstrated_counterexample")
        out = z3_server.tool_z3_counterexample(
            {"lhs": "(x+y)**2", "rhs": "x**2+2*x*y+y**2"})
        self.assertEqual(out["verdict"], "unsat")
        self.assertEqual(out["epistemic_status"], "demonstrated_within_bounds")
        out = z3_server.tool_z3_counterexample(
            {"lhs": "x*x", "rhs": "x", "bounded": False})
        self.assertEqual(out["verdict"], "sat")  # x=2 or x=-1... x*x!=x

    def test_constraints_model_and_unsat(self):
        out = z3_server.tool_z3_solve_constraints(
            {"constraints": ["x*x == 2", "x > 0"], "domain": "real"})
        self.assertEqual(out["verdict"], "sat")
        out = z3_server.tool_z3_solve_constraints(
            {"constraints": ["x*x == 2"], "domain": "int", "bounded": False})
        self.assertEqual(out["verdict"], "unsat")
        self.assertEqual(out["epistemic_status"], "demonstrated_by_smt_unsat")
        with self.assertRaises(Rejected):
            z3_server.tool_z3_solve_constraints(
                {"constraints": ["__import__('os') == 1"]})


class McpProtocol(unittest.TestCase):
    def test_sympy_list_call_and_z3_list(self):
        tools = sympy_server.handle(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
        self.assertEqual(len(tools), 8)
        call = sympy_server.handle(
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "kaprekar_orbit", "arguments": {"value": "1000"}}})
        self.assertFalse(call["result"]["isError"])
        self.assertEqual(call["result"]["structuredContent"]["attractor"], ["6174"])
        bad = sympy_server.handle(
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "sympy_simplify",
                        "arguments": {"expr": "__import__('os')"}}})
        self.assertTrue(bad["result"]["isError"])
        ztools = z3_server.handle(
            {"jsonrpc": "2.0", "id": 5, "method": "tools/list"})["result"]["tools"]
        self.assertEqual([t["name"] for t in ztools],
                         ["z3_counterexample", "z3_solve_constraints"])


def _literal_assignment(path, name):
    tree = ast.parse(pathlib.Path(path).read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} not found in {path}")


class ConfigInvariants(unittest.TestCase):
    """Profiles/catalog/gate/trigger coherence (read-only, skip if absent)."""

    def test_gate_allows_math_tools_and_denies_destructive(self):
        gate = os.path.join(ROOT, "hooks", "tool_call_before_gate.py")
        if not os.path.exists(gate):
            self.skipTest("gate hook absent")
        read = _literal_assignment(gate, "MCP_READ_NAME")
        ask = _literal_assignment(gate, "MCP_ASK_NAME")
        math_tools = list(sympy_server.TOOLS) + list(z3_server.TOOLS)
        for tool in math_tools:
            name = f"mcp_fangbridge_{tool}"
            self.assertTrue(any(re.search(p, name) for p in read), tool)
            self.assertFalse(any(re.search(p, name) for p in ask), tool)
        payload = json.dumps({"tool_name": "mcp_fangbridge_kaprekar_orbit",
                              "tool_input": {"value": "1000"}})
        proc = subprocess.run([sys.executable, gate], input=payload,
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.stdout.strip(), "")  # allow implicito

    def test_trigger_map_matematica(self):
        router = os.path.join(ROOT, "mcp-servers", "fangbridge_meta_router.py")
        if not os.path.exists(router):
            self.skipTest("meta-router absent")
        trigger_map = _literal_assignment(router, "TRIGGER_MAP")
        math_entries = [e for e in trigger_map if e[2] == "matematica"]
        self.assertGreaterEqual(len(math_entries), 2)
        for _pattern, _seq, _prof, _cat, status, base in math_entries:
            # Fase39: trigger Lean potential (backend assente), gli
            # altri matematica restano promoted.
            self.assertIn(status, ("promoted", "potential"))
            self.assertGreaterEqual(base, 0.55)
        self.assertGreaterEqual(
            sum(1 for e in math_entries if e[4] == "promoted"), 2)
        joined = " ".join(e[0] for e in math_entries)
        for keyword in ("kaprekar", "controesempio", "simbolico"):
            self.assertIn(keyword, joined)
        servers = {s for e in math_entries for s, _t in e[1]}
        self.assertTrue({"fangbridge-sympy", "fangbridge-z3"} <= servers)

    def test_profiles_and_catalog_if_present(self):
        prof = os.path.join(ROOT, "mcp-profiles", "matematica.json")
        catalog_path = os.path.join(ROOT, "mcp-catalog.json")
        if not (os.path.exists(prof) and os.path.exists(catalog_path)):
            self.skipTest("profiles/catalog absent (gitignored runtime config)")
        servers = json.loads(pathlib.Path(prof).read_text())["servers"]
        # Fase39 lean + Fase42 ortools experimental; Fase45 RAG attivo.
        self.assertEqual(set(servers), {"fangbridge-sympy", "fangbridge-z3",
                                        "fangbridge-epistemic",
                                        "fangbridge-lean",
                                        "fangbridge-ortools",
                                        "fangbridge-kaprekar-rag"})
        for cfg in servers.values():
            self.assertEqual(cfg.get("env"), {})  # zero secrets
        self.assertIn("kaprekar1", servers["fangbridge-z3"]["command"])
        coding = json.loads(pathlib.Path(ROOT, "mcp-profiles", "coding.json")
                            .read_text())["servers"]
        self.assertNotIn("fangbridge-sympy", coding)  # moved to matematica
        catalog = json.loads(pathlib.Path(catalog_path).read_text())["servers"]
        self.assertEqual(catalog["fangbridge-sympy"]["_profile"], "matematica")
        self.assertEqual(catalog["fangbridge-z3"]["_profile"], "matematica")
        self.assertEqual(catalog["fangbridge-z3"]["_status"], "active")


if HAS_HYPOTHESIS:
    class Properties(unittest.TestCase):
        @given(st.integers(min_value=0, max_value=9999))
        @settings(max_examples=200, deadline=None)
        def test_orbit_width4_ends_6174_or_zero(self, v):
            out = sympy_server.tool_kaprekar_orbit({"value": str(v), "width": 4})
            self.assertIn(out["attractor"], (["6174"], ["0000"]))

        @given(st.integers(min_value=2, max_value=8),
               st.integers(min_value=0, max_value=10**8 - 1))
        @settings(max_examples=200, deadline=None)
        def test_step_invariant_multiple_of_9_and_bounded(self, width, v):
            value = v % (10**width)
            result = sympy_server.kaprekar_step(value, width)
            self.assertEqual(result % 9, 0)
            self.assertTrue(0 <= result < 10**width)

        @given(st.lists(st.integers(min_value=-50, max_value=50),
                        min_size=1, max_size=6))
        @settings(max_examples=100, deadline=None)
        def test_parser_accepts_generated_polynomials(self, coeffs):
            expr = "+".join(f"({c})*x**{i}" for i, c in enumerate(coeffs))
            parse_expression(expr)  # must not raise

        @given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz_0123456789.",
                       min_size=1, max_size=30))
        @settings(max_examples=200, deadline=None)
        def test_parser_never_crashes_on_garbage_names(self, text):
            with contextlib.suppress(Rejected):
                parse_expression(text)  # typed rejection is the only failure


if __name__ == "__main__":
    unittest.main()
