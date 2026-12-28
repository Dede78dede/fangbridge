"""Doctest for logging.py."""
import sys, os
sys.path.insert(0, "src")

def test_doctest():
    """Run doctest on logging.py."""
    import doctest
    results = doctest.testfile("src/fangbridge/utils/logging.py", module_relative=False, optionflags=doctest.ELLIPSIS)
    assert results.failed == 0, f"{results.failed} doctest failures"
