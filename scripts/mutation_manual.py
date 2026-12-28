#!/usr/bin/env python3
"""Manual mutation testing v7 — skip comments, docstrings, type annotations."""
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile

TARGET = os.path.expanduser("~/.deepseek/src/fangbridge/utils/math_utils.py")
TEST = os.path.expanduser("~/.deepseek/tests/test_property_math.py")
SRC = os.path.expanduser("~/.deepseek/src")

with open(TARGET) as f:
    original = f.read()
original_lines = original.split("\n")

tree = ast.parse(original)
func_ranges = {}
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef):
        func_ranges[node.name] = (node.lineno - 1, node.end_lineno)

TESTED = {"cosine_similarity", "kahan_dot", "ebbinghaus_weight", "fuzzy_equal"}

# Smart filtering: skip comments, docstrings, annotations
mutations = []
in_docstring = False
for i, line in enumerate(original_lines):
    s = line.strip()

    # Track docstring boundaries (triple quotes)
    if s.startswith('"""') or s.startswith("'''"):
        in_docstring = not in_docstring
        continue
    if in_docstring:
        continue

    # Skip comment lines
    if s.startswith('#'):
        continue

    in_tested = any(start <= i < end for name, (start, end) in func_ranges.items() if name in TESTED)
    if not in_tested:
        continue

    # Skip type annotation arrows
    code_part = line.split('#')[0]
    if '->' in code_part:
        continue

    # Skip if the operator is inside a string/f-string
    # Simple heuristic: if the line is just a raise with f-string, skip
    if 'raise' in code_part and ('f"' in code_part or "f'" in code_part):
        continue

    if re.search(r'\b\+\b', code_part) and '+=' not in code_part:
        mut = re.sub(r'\b\+\b', '-', code_part, count=1) + (line[len(code_part):] if '#' in line else '')
        if mut != line:
            mutations.append(("+->-", i, mut))

    if re.search(r'(?<!\=)\b-\b(?!\>)', code_part):
        mut = re.sub(r'(?<!\=)\b-\b(?!\>)', '+', code_part, count=1) + (line[len(code_part):] if '#' in line else '')
        if mut != line:
            mutations.append(("-->+", i, mut))

    if '>=' in code_part:
        mutations.append((">=-><=", i, line.replace('>=', '<=', 1)))

    if '<=' in code_part:
        mutations.append(("<=->>=", i, line.replace('<=', '>=', 1)))

    if re.search(r'(?<!\=)>(?!\=)', code_part):
        mutations.append((">-><", i, re.sub(r'(?<!\=)>(?!\=)', '<', code_part, count=1) + (line[len(code_part):] if '#' in line else '')))

print(f"Mutations (excl. comments/docstrings/annotations): {len(mutations)}")

def run_test(lines, tmpdir):
    target_rel = os.path.relpath(TARGET, SRC)
    target_path = os.path.join(tmpdir, "src", target_rel)
    test_path = os.path.join(tmpdir, "tests", "test_property_math.py")

    with open(target_path, 'w') as f:
        f.write("\n".join(lines))

    with open(TEST) as f:
        test_content = f.read()
    test_content = test_content.replace(
        'os.path.expanduser("~/.deepseek/src")',
        '"' + tmpdir + '/src"'
    )
    with open(test_path, 'w') as f:
        f.write(test_content)

    r = subprocess.run(
        ["python3", "-m", "pytest", "tests/test_property_math.py", "-q", "--tb=no"],
        capture_output=True, text=True, timeout=15, cwd=tmpdir
    )
    return r.returncode == 0, r.stderr

# Baseline
baseline_dir = tempfile.mkdtemp(prefix="mut_base_")
shutil.copytree(SRC, os.path.join(baseline_dir, "src"),
               ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
               dirs_exist_ok=True)
os.makedirs(os.path.join(baseline_dir, "tests"), exist_ok=True)

passed, err = run_test(original_lines, baseline_dir)
if not passed:
    print("Baseline FAILED:", err[:300])
    sys.exit(1)
shutil.rmtree(baseline_dir)
print("Baseline passed\n")

killed = 0
survived = 0

for j, (mtype, lineno, new_line) in enumerate(mutations):
    mutant_lines = original_lines.copy()
    mutant_lines[lineno] = new_line

    if "\n".join(mutant_lines) == original:
        continue

    tmpdir = tempfile.mkdtemp(prefix="mut_")
    shutil.copytree(SRC, os.path.join(tmpdir, "src"),
                   ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                   dirs_exist_ok=True)
    os.makedirs(os.path.join(tmpdir, "tests"), exist_ok=True)

    try:
        test_passed, _ = run_test(mutant_lines, tmpdir)
        if test_passed:
            survived += 1
            is_str = 'f"' in original_lines[lineno] or "f'" in original_lines[lineno]
            print(f"  SURVIVED: {mtype} line {lineno+1} {'[STRING]' if is_str else '[CODE]'}: {original_lines[lineno].strip()[:70]}")
        else:
            killed += 1
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

total = killed + survived
score = killed / total * 100 if total > 0 else 0
print(f"Killed: {killed}/{total} | Survived: {survived}/{total}")
print(f"Score: {score:.1f}% {'OK' if score >= 80 else 'NEED >80%'}")
