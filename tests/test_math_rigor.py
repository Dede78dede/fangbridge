"""Tests for math rigor — IEEE 754 compliance."""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_ebbinghaus_direct():
    """Ebbinghaus formula: weight = exp(-t/tau)."""
    def ebbinghaus_weight(hours, tau=24.0):
        return math.exp(-hours / tau)
    assert math.isclose(ebbinghaus_weight(0.0), 1.0, rel_tol=1e-9)
    assert math.isclose(ebbinghaus_weight(24.0, tau=24.0), 1.0 / math.e, rel_tol=0.01)
    assert ebbinghaus_weight(1000.0) < 1e-10
    assert ebbinghaus_weight(1.0) > ebbinghaus_weight(2.0)  # Monotonic decay


def test_cosine_direct():
    """Cosine similarity pure Python."""
    def cosine_similarity(v1, v2):
        dot = sum(a*b for a,b in zip(v1, v2))
        n1 = math.sqrt(sum(a*a for a in v1))
        n2 = math.sqrt(sum(b*b for b in v2))
        if math.isclose(n1, 0.0) or math.isclose(n2, 0.0):
            return 0.0
        return dot / (n1 * n2)
    assert math.isclose(cosine_similarity([1,2,3], [1,2,3]), 1.0)
    assert math.isclose(cosine_similarity([1,0], [0,1]), 0.0)
    assert cosine_similarity([0,0], [1,2]) == 0.0


def test_float_precision():
    """IEEE 754: 0.1 + 0.2 != 0.3 exactly."""
    assert 0.1 + 0.2 != 0.3  # Classic IEEE 754
    assert math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9)  # Correct comparison


def test_memory_uses_new_formula():
    """Verify memory.py contains ebbinghaus_weight function."""
    content = (ROOT / "mcp-servers/fangbridge_memory.py").read_text(encoding="utf-8")
    assert "ebbinghaus_weight" in content, "Ebbinghaus not in memory.py"
    # Fase 30: cosine lives in utils.math_utils, memory keeps ebbinghaus/isclose.
    math_utils = (ROOT / "src/fangbridge/utils/math_utils.py").read_text(encoding="utf-8")
    assert "def cosine_similarity" in math_utils
    assert "math.isclose" in content, "math.isclose not in memory.py"
