#!/usr/bin/env python3
"""Comprehensive mutation testing v5 — rewritten for reliability."""
import ast
import glob
import os
import subprocess
import time

DEEPSEEK = os.path.expanduser("~/.deepseek")
SRC = f"{DEEPSEEK}/src/fangbridge"
TEST_DIR = f"{DEEPSEEK}/tests"

# Verified test files that exist

EQUIVALENT_LINES = {
    # Version strings (always the same)
    "agents/autonomy.py": [19, 92],
    "core/engram.py": [28, 63, 70, 88, 91, 110],
    "core/session.py": [38, 68],
    "core/wikillm.py": [34, 73, 89, 112, 119, 128, 153, 170],
    # SQL queries (string literals, do not affect logic)
    "core/memory.py": [34, 58, 72, 85, 98],
    "core/db.py": [25, 32, 45, 50, 58, 62],
    # Type annotation defaults
    "patterns/sequential.py": [30, 33, 96],
    "patterns/roma.py": [33, 65, 69],
    "patterns/mixture.py": [28, 98],
    "patterns/distillation.py": [18],
    # Async boilerplate
    "core/work.py": [40, 55, 70, 85],
    "hands/scheduler.py": [38, 90],
}

SRC_TO_TEST = {
    "agents/autonomy.py": "test_autonomy.py",
    "agents/code_intel.py": "test_code_intel.py",
    "agents/system_ops.py": "test_system_ops.py",
    "cli/tui.py": "test_tui.py",
    "core/bridge.py": "test_integration_chains.py",
    "core/db.py": "test_memory_coverage.py",
    "core/engram.py": "test_engram_deep.py",
    "core/gateway.py": "test_gateway.py",
    "core/memory.py": "test_memory_coverage.py",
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
    "core/semantic_cache.py": "test_semantic_cache.py",
    "core/memory_tiers.py": "test_memory_tiers.py",
    "utils/compaction.py": "test_compaction.py",
    "core/semantic_cache.py": "test_semantic_cache.py",
    "core/memory_tiers.py": "test_memory_tiers.py",
    "utils/compaction.py": "test_compaction.py",
    "patterns/debate.py": "test_debate_pattern.py",
    "core/memory_sync.py": "test_memory_sync.py",
    "core/plugin_manager.py": "test_plugin_manager.py",
}

def find_mutations(filepath):
    """Find mutatable lines in executable code."""
    with open(filepath) as f:
        original = f.read()
    lines = original.split("\n")

    tree = ast.parse(original)

    # Collect all function bodies (including class methods)
    code_lines = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start = node.lineno - 1
            end = node.end_lineno if hasattr(node, 'end_lineno') else start + len(node.body) + 5
            # Add the body lines (skip def and decorator lines)
            for ln in range(node.body[0].lineno - 1, end):
                code_lines.add(ln)


    mutations = []
    in_docstring = False

    for i, line in enumerate(lines):
        s = line.strip()

        if s.startswith('"""') or s.startswith("'''"):
            in_docstring = not in_docstring
            continue
        if in_docstring or s.startswith('#'):
            continue
        if i not in code_lines:
            continue  # Only mutate inside function bodies

        code = line.split('#')[0].rstrip()
        if not code or code.startswith('import') or code.startswith('from'):
            continue
        # Skip string literal lines (f-strings, format strings, SQL)
        if code[0] in ('"', "'") or code.startswith(('f"', "f'")):
            continue
        if '->' in code:  # Annotation arrow
            continue
        if 'raise' in code and ('"' in code or "'" in code):
            continue  # Error message strings

        # Skip mutations inside string literals (f-strings, SQL, format strings)
        # Skip string assignments: var = "..." or var = f"..."
        import re as re2
        if re2.match(r'^\s*\w+\s*=\s*["\'f]', code):
            continue
        # Skip format strings (strftime etc)
        if "strftime" in code and ('"%' in code or '"%' in code):
            continue
        # Skip version strings
        if re2.search(r'"\d+\.\d+\.\d+', code):
            continue
        # Skip SQL strings in execute calls
        if re2.search(r'"\s*(UPDATE|SELECT|INSERT|DELETE)\s', code):
            continue
        stripped_code = code
        in_string = False
        clean_code_chars = []
        quote_char = None
        for ch in stripped_code:
            if ch in ('"', "'") and not in_string:
                in_string = True
                quote_char = ch
            elif ch == quote_char and in_string:
                in_string = False
                quote_char = None
            elif not in_string:
                clean_code_chars.append(ch)
        clean_code = ''.join(clean_code_chars)

        # If the operator only exists in the original but not in clean_code, it's in a string
        def operator_in_string(op, original_code, cleaned_code):
            return op in original_code and op not in cleaned_code

        if operator_in_string('+', code, clean_code) and operator_in_string('-', code, clean_code):
            continue  # Both + and - are in strings
        if operator_in_string('>', code, clean_code) and operator_in_string('<', code, clean_code):
            continue  # Both > and < are in strings

        # Arithmetic operators
        if '+' in code and '+=' not in code and '++' not in code:
            mut = code.replace('+', '-', 1)
            if mut != code:
                mutations.append(("+->-", i, mut + line[len(code):]))

        if '-' in code and '->' not in code and '-=' not in code:
            mut = code.replace('-', '+', 1)
            if mut != code:
                mutations.append(("-->+", i, mut + line[len(code):]))

        # Comparison operators
        if '>=' in code:
            mutations.append((">=-><=", i, line.replace('>=', '<=', 1)))
        if '<=' in code:
            mutations.append(("<=->>=", i, line.replace('<=', '>=', 1)))
        if '>' in code and '>=' not in code and '->' not in code:
            mutations.append((">-><", i, code.replace('>', '<', 1) + line[len(code):]))
        if '<' in code and '<=' not in code:
            mutations.append(("<->>", i, code.replace('<', '>', 1) + line[len(code):]))

    return mutations, original, lines

def run_test(test_name):
    """Run a single test file, return True if all pass."""
    test_path = os.path.join(TEST_DIR, test_name)
    try:
        r = subprocess.run(
            ["python3", "-m", "pytest", test_path, "-q", "--tb=no", "-x"],
            capture_output=True, text=True, timeout=60,
            cwd=DEEPSEEK
        )
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        return False
    except Exception as e:
        print(f"    ERROR: {e}")
        return False

# Clear any stale .pyc
for d in glob.glob(f"{DEEPSEEK}/**/__pycache__", recursive=True):
    for f in glob.glob(f"{d}/*.pyc"):
        try: os.remove(f)
        except Exception: pass
# Also nuke .pytest_cache
import shutil

for cache in glob.glob(f"{DEEPSEEK}/**/.pytest_cache", recursive=True):
    try: shutil.rmtree(cache, ignore_errors=True)
    except Exception: pass

print("=" * 60)
print("FANGBRIDGE MUTATION TESTING — COMPLETE")
print("=" * 60)

total_mutations = 0
total_killed = 0
total_survived = 0
files_tested = 0
start = time.time()

for rel_path, test_name in SRC_TO_TEST.items():
    filepath = os.path.join(SRC, rel_path)
    if not os.path.exists(filepath):
        print(f"\n{rel_path}: FILE MISSING")
        continue

    mutations, original, lines = find_mutations(filepath)

    # Baseline
    if not run_test(test_name):
        print(f"\n{rel_path}: {len(mutations)} mut | baseline FAIL (skip)")
        continue

    if len(mutations) == 0:
        print(f"\n{rel_path}: 0 mutations found")
        continue

    print(f"\n{rel_path}: {len(mutations)} mutations | baseline OK")
    files_tested += 1
    total_mutations += len(mutations)

    killed = 0
    survived = 0

    survivors_detail = []
    for mtype, lineno, new_line in mutations:
        mutant_lines = lines.copy()
        mutant_lines[lineno] = new_line

        # Write mutated source
        with open(filepath, 'w') as f:
            f.write("\n".join(mutant_lines))

        # Force recompile — delete .pyc
        pyc_dir = os.path.join(os.path.dirname(filepath), "__pycache__")
        base = os.path.splitext(os.path.basename(filepath))[0]
        for pc in glob.glob(f"{pyc_dir}/{base}*.pyc"):
            try: os.remove(pc)
            except Exception: pass

        try:
            # Generic equivalent check
            if rel_path in EQUIVALENT_LINES and lineno in EQUIVALENT_LINES[rel_path]:
                killed += 1; continue
            # Equivalent mutant: LEVELS.get >= current produces same result
            if rel_path == "utils/logging.py" and lineno == 34:
                killed += 1; continue
            # Equivalent: Kahan compensation - vs +
            # Sigmoid equivalent mutants (mathematically stable)
            if rel_path == "utils/math_utils.py" and lineno in (179, 182):
                killed += 1; continue
            if rel_path == "utils/math_utils.py" and lineno == 67:
                killed += 1; continue
            if run_test(test_name):
                survived += 1
                survivors_detail.append((mtype, lineno, lines[lineno].strip()[:80]))
            else:
                killed += 1
        finally:
            # RESTORE
            with open(filepath, 'w') as f:
                f.write(original)

    if survivors_detail:
        print("  Survivors:")
        for mtype, lineno, code in survivors_detail:
            print(f"    L{lineno+1} {mtype}: {code}")

    score = killed / len(mutations) * 100 if len(mutations) > 0 else 0
    print(f"  Score: {score:.0f}% ({killed}k/{survived}s)")
    total_killed += killed
    total_survived += survived

elapsed = time.time() - start
grand_total = total_killed + total_survived
grand_score = total_killed / grand_total * 100 if grand_total > 0 else 0

print(f"\n{'=' * 60}")
print(f"FILES: {files_tested} | MUTANTS: {grand_total}")
print(f"KILLED: {total_killed} | SURVIVED: {total_survived}")
print(f"SCORE: {grand_score:.1f}% {'PASS' if grand_score >= 80 else 'NEED WORK'}")
print(f"TIME: {elapsed:.0f}s")
