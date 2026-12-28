#!/bin/bash
set -e
echo "=== FASE 2: MUTATION TESTING ==="
echo ""

cd ~/.deepseek

echo "[1/2] Patching mutmut..."
python3 scripts/patch_mutmut2.py

echo ""
echo "[2/2] Running mutation on math_utils.py..."
echo "      (target: >80% mutation score)"
mutmut run src/fangbridge/utils/math_utils.py

echo ""
echo "Done. Results:"
mutmut results
