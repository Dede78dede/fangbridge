#!/usr/bin/env python3
"""Patch mutmut for Linux — /proc PermissionError fix."""
import os

MUTMAIN = os.path.expanduser("~/.local/lib/python3.13/site-packages/mutmut/__main__.py")

with open(MUTMAIN) as f:
    lines = f.read().split("\n")

# Fix 1: exists() with PermissionError guard
for i, line in enumerate(lines):
    if "if target_path.exists():" in line and i < 220:
        indent = line[:len(line) - len(line.lstrip())]
        lines[i] = (
            f"{indent}try:\n"
            f"{indent}    target_path_exists = os.path.exists(str(target_path))\n"
            f"{indent}except PermissionError:\n"
            f"{indent}    target_path_exists = False\n"
            f"{indent}if target_path_exists:"
        )
        break

# Fix 2: Skip /proc and /sys in file walk
for i, line in enumerate(lines):
    if i > 180 and i < 210 and "source_path = Path(root) / name" in line:
        indent = line[:len(line) - len(line.lstrip())]
        lines.insert(i+1, f'{indent}if str(source_path).startswith("/proc") or str(source_path).startswith("/sys"):')
        lines.insert(i+2, f'{indent}    continue')
        break

# Fix 3: shutil.copy2 safe
for i, line in enumerate(lines):
    if i > 200 and i < 230 and "shutil.copy2(source_path, target_path)" in line and "try" not in lines[i-1]:
        indent = line[:len(line) - len(line.lstrip())]
        lines[i] = f'{indent}try:\n{indent}    shutil.copy2(source_path, target_path)\n{indent}except (PermissionError, OSError):\n{indent}    pass'
        break

with open(MUTMAIN, 'w') as f:
    f.write("\n".join(lines))

import subprocess

r = subprocess.run(["python3", "-c", "from mutmut.__main__ import cli; print('ok')"],
                   capture_output=True, text=True, timeout=5)
print("Patched" if r.returncode == 0 else "FAILED: " + r.stderr[:100])
