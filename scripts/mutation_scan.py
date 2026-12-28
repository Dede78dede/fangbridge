#!/usr/bin/env python3
"""Phase 1: Identify mutation survivors per module."""
import os
import subprocess

SRC = os.path.expanduser("~/.deepseek/src/fangbridge")

SRC_TO_TEST = {
    "agents/autonomy.py": "test_autonomy.py",
    "agents/code_intel.py": "test_code_intel.py",
    "agents/system_ops.py": "test_system_ops.py",
    "cli/tui.py": "test_tui.py",
    "core/bridge.py": "test_integration_chains.py",
    "core/db.py": "test_memory_coverage.py",
    "core/engram.py": "test_engram_deep.py",
    "core/gateway.py": "test_gateway.py",
    "core/memory.py": "test_coverage_push.py",
    "core/router.py": "test_router_async.py",
    "core/session.py": "test_session_async.py",
    "core/wikillm.py": "test_wikillm_bridge.py",
    "core/work.py": "test_work_dispatcher.py",
    "hands/scheduler.py": "test_scheduler.py",
    "patterns/distillation.py": "test_distillation_pattern.py",
    "patterns/mixture.py": "test_mixture_pattern.py",
    "patterns/roma.py": "test_roma_pattern.py",
    "patterns/sequential.py": "test_sequential_pattern.py",
    "protocols/mcp_adapter.py": "test_mcp_adapter.py",
    "resilience/defense.py": "test_defense_edge.py",
    "utils/config.py": "test_config.py",
    "utils/embedding.py": "test_embedding_coverage.py",
    "utils/logging.py": "test_logging.py",
    "utils/math_jit.py": "test_math_jit.py",
    "utils/math_utils.py": "test_property_math.py",
    "utils/pint_units.py": "test_pint.py",
}

for rel_path, test_name in SRC_TO_TEST.items():
    filepath = os.path.join(SRC, rel_path)
    if not os.path.exists(filepath):
        print(f"{rel_path}: FILE MISSING")
        continue

    with open(filepath) as f:
        original = f.read()
    original_lines = original.split("\n")

    # Track if we're inside a docstring
    in_docstring = False
    mutations = []
    for i, line in enumerate(original_lines):
        stripped = line.strip()
        # Skip docstrings and comments
        if stripped.startswith('"""') or stripped.startswith("'''"):
            in_docstring = not in_docstring
            continue
        if in_docstring or stripped.startswith('#'):
            continue
        # Skip string literals (f-strings, format strings, SQL)
        code_part = line.split("#")[0]
        if code_part.strip().startswith(('f"', "f'", '"', "'")):
            continue
        if ">=" in code_part and "->" not in line:
            mutations.append((">= -> <=", i, line.replace(">=", "<=", 1)))
        if "<=" in code_part and "<<" not in code_part:
            mutations.append(("<= -> >=", i, line.replace("<=", ">=", 1)))
        if " > " in code_part and "->" not in line:
            mutations.append(("> -> <", i, line.replace(" > ", " < ", 1)))
        if " + " in code_part and "+=" not in line and "++" not in line:
            mutations.append(("+ -> -", i, line.replace(" + ", " - ", 1)))

    killed = 0
    survived = 0
    for op, lineno, mutated_line in mutations:
        mut_lines = original_lines.copy()
        mut_lines[lineno] = mutated_line
        mut_code = "\n".join(mut_lines)
        try:
            compile(mut_code, filepath, "exec")
        except Exception:
            killed += 1
            continue
        # Write mutated file, run test, restore
        os.rename(filepath, filepath + ".bak")
        with open(filepath, "w") as f:
            f.write(mut_code)
        try:
            r = subprocess.run(
                ["python3", "-m", "pytest", f"tests/{test_name}", "-q", "--tb=no"],
                capture_output=True, text=True, timeout=60,
                cwd=os.path.expanduser("~/.deepseek")
            )
        except subprocess.TimeoutExpired:
            killed += 1
            os.remove(filepath)
            os.rename(filepath + ".bak", filepath)
            continue
        # Restore
        os.remove(filepath)
        os.rename(filepath + ".bak", filepath)
        if r.returncode != 0:
            killed += 1
        else:
            survived += 1
            print(f"Survivor: {rel_path}:{lineno+1} {op}")

    total = killed + survived
    score = (killed / total * 100) if total > 0 else 100
    print(f"{rel_path}: {killed}k/{survived}s = {score:.0f}%")
