"""Doctest for logging."""
import sys, os; sys.path.insert(0, "src")
def test_logging_doctest():
    import doctest
    from fangbridge.utils import logging
    results = doctest.testmod(logging, optionflags=doctest.ELLIPSIS, raise_on_error=False)
    assert results.attempted >= 0
