import json as _json
import os as _os
import subprocess as _subprocess
import sys as _sys
import tempfile as _tf
from pathlib import Path as _Path

import pytest
from hypothesis import settings

_PROJECT_ROOT = _Path(__file__).resolve().parents[1]
_SOURCE_PATH = str(_PROJECT_ROOT / "src")
_sys.path.insert(0, _SOURCE_PATH)
_pythonpath = _os.environ.get("PYTHONPATH", "").split(_os.pathsep)
if _SOURCE_PATH not in _pythonpath:
    _os.environ["PYTHONPATH"] = _os.pathsep.join(
        [_SOURCE_PATH, *[path for path in _pythonpath if path]]
    )

# CI-friendly Hypothesis settings: fast examples, no shrinking
settings.register_profile("ci", max_examples=20, deadline=None)
settings.register_profile("dev", max_examples=50)
settings.load_profile("ci")  # Default for test suite

# Public tests must never read or write a developer's persistent home state.
_iso_context = _tf.TemporaryDirectory(prefix="fangbridge-tests-")
_iso = _iso_context.name
_TEST_HOME = _os.path.join(_iso, "home")
_os.makedirs(_TEST_HOME, exist_ok=True)
_os.environ["HOME"] = _TEST_HOME
_os.environ["XDG_DATA_HOME"] = _os.path.join(_iso, "xdg-data")
_os.environ["XDG_CONFIG_HOME"] = _os.path.join(_iso, "xdg-config")
_os.environ["XDG_CACHE_HOME"] = _os.path.join(_iso, "xdg-cache")
_os.environ["FB_SYNC_DIR"] = _os.path.join(_iso, "sync")
_os.environ["FB_WIKI_DIR"] = _os.path.join(_iso, "wiki")

_FASE83_WORKER_CODE = """
import json
import sys
from pathlib import Path

from fangbridge.eval_cascade import load_tasks, run_baseline

try:
    result = run_baseline(load_tasks(Path(sys.argv[1])))
    print(json.dumps({
        "pass": result["pass"],
        "tasks": result["tasks"],
        "gates": result["gates"],
        "route_accuracy": result["route_accuracy"],
        "rss_mb": result["rss_mb"],
    }))
except Exception as exc:
    print(json.dumps({"worker_error": str(exc)}))
"""


def pytest_sessionfinish(session, exitstatus):
    """Remove the isolated test home after the test session."""
    _iso_context.cleanup()


def _run_fase83_baseline(dataset):
    """Measure one baseline in a fresh process so ru_maxrss cannot accumulate."""
    env = {
        "PATH": _os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": _os.environ.get("HOME", "/tmp"),
        "PYTHONPATH": _SOURCE_PATH,
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    completed = _subprocess.run(
        [_sys.executable, "-u", "-c", _FASE83_WORKER_CODE, str(dataset)],
        cwd=_PROJECT_ROOT, env=env, capture_output=True, text=True,
        timeout=30, check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Fase83 worker exit {completed.returncode}: "
            f"{completed.stderr[-2000:]}"
        )
    lines = completed.stdout.splitlines()
    if not lines:
        raise RuntimeError("Fase83 worker exited without a response")
    result = _json.loads(lines[-1])
    if "worker_error" in result:
        raise RuntimeError(result["worker_error"])
    return result


@pytest.fixture(scope="class")
def fase83_baseline_worker(request):
    request.cls.run_fase83_baseline = staticmethod(_run_fase83_baseline)
