"""FASE E: Doctest — verify docstring examples."""
import sys, os, doctest, pytest
sys.path.insert(0, "src")

class TestDoctests:
    def test_math_utils_doctests(self):
        """E1: math_utils docstring examples."""
        import fangbridge.utils.math_utils as mod
        results = doctest.testmod(mod, raise_on_error=False, verbose=False)
        assert results.failed == 0, f"{results.failed} doctest failures in math_utils"
    
    def test_embedding_doctests(self):
        """E2: embedding docstring examples."""
        import fangbridge.utils.embedding as mod
        results = doctest.testmod(mod, raise_on_error=False, verbose=False)
        assert results.failed == 0, f"{results.failed} doctest failures in embedding"
    
    def test_config_doctests(self):
        """E3: config docstring examples."""
        import fangbridge.utils.config as mod
        results = doctest.testmod(mod, raise_on_error=False, verbose=False)
        assert results.failed == 0, f"{results.failed} doctest failures in config"

    def test_compaction_doctests(self):
        """Compaction docstring examples."""
        import fangbridge.utils.compaction as mod
        results = doctest.testmod(mod, raise_on_error=False, verbose=False)
        assert results.failed == 0, f"{results.failed} doctest failures in compaction"
    
    def test_semantic_cache_doctests(self):
        """Semantic cache docstring examples."""
        import fangbridge.core.semantic_cache as mod
        results = doctest.testmod(mod, raise_on_error=False, verbose=False)
        assert results.failed == 0, f"{results.failed} doctest failures in semantic_cache"
