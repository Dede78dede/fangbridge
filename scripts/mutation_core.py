#!/usr/bin/env python3
"""Mutation test on core modules: defense, config, db, session."""
import os
import subprocess
import sys

sys.path.insert(0, '/path/to/fangbridge/src')
os.chdir('/path/to/fangbridge')

def test_mutations(module_path, test_file, mutations):
    with open(module_path) as f:
        original = f.read()

    killed = 0
    survived = 0
    survivors = []

    for desc, (orig, mut) in mutations:
        mutated = original.replace(orig, mut)
        if mutated == original:
            continue

        with open(module_path, 'w') as f:
            f.write(mutated)

        r = subprocess.run(["python3", "-m", "pytest", test_file, "-q", "--tb=no"],
                          capture_output=True, text=True, timeout=5)
        if "FAILED" in r.stdout or r.returncode != 0:
            killed += 1
        else:
            survived += 1
            survivors.append((desc, orig[:40], mut[:40]))

    # Restore original
    with open(module_path, 'w') as f:
        f.write(original)

    total = killed + survived
    score = (killed / total * 100) if total > 0 else 0
    return score, killed, total, survivors

# ── CONFIG MUTATIONS ──
config_mutations = [
    ("singleton cache", ('_config_cache = None', '_config_cache = {}')),
    ("dict copy", ('dict(_defaults)', '_defaults.copy()')),  # equivalent, no test impact
    ("ram check > 0", ('get_int("FB_RAM_MIN_MB") > 0', 'get_int("FB_RAM_MIN_MB") < 0')),
]

score, k, t, surv = test_mutations(
    "src/fangbridge/utils/config.py",
    "tests/test_config_85.py tests/test_config_loader_full.py",
    config_mutations)
name = "config.py"
print(f"  {name}: {score:.0f}% ({k}/{t})" + (f" | survivors: {[s[0] for s in surv]}" if surv else ""))

# ── DB MUTATIONS ──
db_mutations = [
    ("init tables count", ('len(self.conn.execute', '0 if False else len(self.conn.execute')),
]

score, k, t, surv = test_mutations(
    "src/fangbridge/core/db.py",
    "tests/test_db.py",
    db_mutations)
name = "db.py"
print(f"  {name}: {score:.0f}% ({k}/{t})" + (f" | survivors: {[s[0] for s in surv]}" if surv else ""))

# ── SESSION MUTATIONS ──
session_mutations = [
    ("create returns", ('return sid', 'return ""')),
]

score, k, t, surv = test_mutations(
    "src/fangbridge/core/session.py",
    "tests/test_session_final.py",
    session_mutations)
name = "session.py"
print(f"  {name}: {score:.0f}% ({k}/{t})" + (f" | survivors: {[s[0] for s in surv]}" if surv else ""))

print("\nMutation test complete")
