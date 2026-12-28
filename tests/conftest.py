
import os as _os0, sys as _sys0
_sys0.path.insert(0, _os0.path.join(_os0.path.dirname(__file__), "..", "src"))
import pytest
from hypothesis import settings

# CI-friendly Hypothesis settings: fast examples, no shrinking
settings.register_profile("ci", max_examples=20, deadline=None)
settings.register_profile("dev", max_examples=50)
settings.load_profile("ci")  # Default for test suite

# Fase29 isolation: tests must not pollute repo data/sync or wiki nested repo.
import os as _os, tempfile as _tf
_iso = _tf.mkdtemp(prefix="fangbridge-tests-")
_os.environ.setdefault("FB_SYNC_DIR", _os.path.join(_iso, "sync"))
_os.environ.setdefault("FB_WIKI_DIR", _os.path.join(_iso, "wiki"))
