"""Doctest for config_loader.py."""
import sys, os
sys.path.insert(0, "src")

def test_doctest():
    """Run doctest on config_loader.py."""
    import doctest
    results = doctest.testfile("src/fangbridge/utils/config_loader.py", module_relative=False, optionflags=doctest.ELLIPSIS)
    assert results.failed == 0, f"{results.failed} doctest failures"
