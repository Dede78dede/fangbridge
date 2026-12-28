#!/usr/bin/env python3
"""Patch mutmut to handle /proc PermissionError."""

mutmain = '/home/user/.local/lib/python3.13/site-packages/mutmut/__main__.py'
with open(mutmain) as f:
    c = f.read()

old = 'if target_path.exists():'
new = 'try:\n                    target_path_exists = target_path.exists()\n                except PermissionError:\n                    continue\n                if target_path_exists:'

if old in c:
    c = c.replace(old, new)
    with open(mutmain, 'w') as f:
        f.write(c)
    print('Patched mutmut')
else:
    print('Pattern not found at line 200')
