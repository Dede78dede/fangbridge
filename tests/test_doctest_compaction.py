"""Doctest for compaction.py."""
import sys, os
sys.path.insert(0, "src")

def test_doctest():
    """Run doctest on compaction.py."""
    import doctest
    from fangbridge.utils import compaction
    results = doctest.testmod(compaction, optionflags=doctest.ELLIPSIS)
    assert results.failed == 0, f"{results.failed} doctest failures"
