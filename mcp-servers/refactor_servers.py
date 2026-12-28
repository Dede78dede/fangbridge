#!/usr/bin/env python3
"""Refactor meccanico dei server legacy sul template condiviso.

Sostituisce il blocco `if __name__ == "__main__":` (loop stdin hand-rolled,
senza handshake initialize) con una chiamata a run_legacy_loop(handle) del
modulo condiviso. La funzione handle() del server resta INTATTA.

Sicurezza: backup in /tmp/fangbridge_refactor_backup/ + py_compile con
rollback automatico in caso di errore.

Uso:
  python3 refactor_servers.py --dry        # anteprima
  python3 refactor_servers.py              # esecuzione
"""
import os
import re
import shutil
import subprocess
import sys

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
BACKUP = "/tmp/fangbridge_refactor_backup"
os.makedirs(BACKUP, exist_ok=True)

NEW_BLOCK = '''if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
'''

DRY = "--dry" in sys.argv
ONLY = [a for a in sys.argv[1:] if not a.startswith("--")]

refactored, skipped, failed = [], [], []


def is_legacy(content):
    return (re.search(r'for \w+ in (?:sys|_s)\.stdin', content) is not None
            and "tools/list" in content
            and "fang_mcp_common" not in content
            and '"initialize"' not in content)


for fname in sorted(os.listdir(BASE)):
    if not fname.endswith(".py"):
        continue
    if fname in ("fang_mcp_common.py", "classify_servers.py", "refactor_servers.py"):
        continue
    if ONLY and fname not in ONLY:
        continue
    fpath = os.path.join(BASE, fname)
    try:
        c = open(fpath).read()
    except Exception:
        continue
    if not is_legacy(c):
        continue
    hm = re.search(r'^def (handle|handle_request|process|route)\(', c, re.M)
    if not hm:
        skipped.append((fname, "handler non riconosciuto"))
        continue
    handler_name = hm.group(1)
    m = re.search(r'^if __name__\s*==\s*["\']__main__["\']\s*:', c, re.M)
    if not m:
        skipped.append((fname, "blocco __main__ non trovato"))
        continue
    block = ('if __name__ == "__main__":\n'
             '    from fang_mcp_common import run_legacy_loop\n'
             '    run_legacy_loop(%s)\n') % handler_name
    new_c = c[:m.start()] + block
    if DRY:
        refactored.append((fname, "DRY-RUN"))
        continue
    shutil.copy2(fpath, os.path.join(BACKUP, fname))
    with open(fpath, "w") as f:
        f.write(new_c)
    r = subprocess.run(["python3", "-m", "py_compile", fpath], capture_output=True)
    if r.returncode != 0:
        shutil.copy2(os.path.join(BACKUP, fname), fpath)  # rollback
        failed.append((fname, r.stderr.decode(errors="replace")[:80]))
    else:
        refactored.append((fname, "OK"))
        try:
            os.remove(fpath + "c")
        except OSError:
            pass

print("refactored: %d" % len(refactored))
print("skipped:    %d" % len(skipped))
for f, why in skipped:
    print("  skip  %s: %s" % (f, why))
print("failed:     %d" % len(failed))
for f, why in failed:
    print("  FAIL  %s: %s" % (f, why))
