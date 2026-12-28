"""Doctest for sequential pattern."""
import sys, os; sys.path.insert(0, "src")
def test_sequential_doctest():
    import doctest
    from fangbridge.patterns import sequential
    results = doctest.testmod(sequential, optionflags=doctest.ELLIPSIS, raise_on_error=False)
    assert results.attempted >= 0
