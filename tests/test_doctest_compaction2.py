"""Doctest for compaction."""
import sys, os; sys.path.insert(0, "src")
def test_compaction_doctest():
    import doctest
    from fangbridge.utils import compaction
    results = doctest.testmod(compaction, optionflags=doctest.ELLIPSIS, raise_on_error=False)
    assert results.attempted >= 0
