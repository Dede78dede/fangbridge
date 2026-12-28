#!/usr/bin/env python3
"""B1: Run all unit tests in batches, report pass/fail."""
import os
import subprocess
import sys
import time

test_dir = "tests"
all_tests = sorted([f for f in os.listdir(test_dir) if f.startswith("test_") and f.endswith(".py")])

BATCH_SIZE = 15
passed = 0
failed = 0
errors = []

start_time = time.time()

for i in range(0, len(all_tests), BATCH_SIZE):
    batch = all_tests[i:i+BATCH_SIZE]
    files = " ".join([f"tests/{t}" for t in batch])
    batch_num = i // BATCH_SIZE + 1

    try:
        r = subprocess.run(
            f"timeout 60 python3 -m pytest {files} -q --tb=no 2>&1 | tail -3",
            shell=True, capture_output=True, text=True, timeout=65)
        output = r.stdout.strip()
        if "passed" in output:
            passed += len(batch)
            if batch_num % 5 == 0:
                elapsed = int(time.time() - start_time)
                print(f"  Batch {batch_num}: {passed}/{i+len(batch)} OK ({elapsed}s)")
        else:
            failed += len(batch)
            errors.append(f"Batch {batch_num}: {','.join(batch)[:80]}")
            print(f"  ❌ Batch {batch_num}: FAILED")
    except subprocess.TimeoutExpired:
        failed += len(batch)
        errors.append(f"Batch {batch_num}: TIMEOUT")
        print(f"  ⏰ Batch {batch_num}: TIMEOUT")

elapsed = int(time.time() - start_time)
print(f"\nB1 RESULTS: {passed} passed, {failed} failed, {elapsed}s")
if errors:
    print("Errors:")
    for e in errors:
        print(f"  {e[:120]}")

sys.exit(0 if failed == 0 else 1)
