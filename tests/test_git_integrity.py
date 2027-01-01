"""Git repository integrity checks for this public checkout."""
import subprocess
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]

def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)

class TestGitIntegrity:
    def test_checkout_is_inside_a_git_worktree(self):
        result = _git("rev-parse", "--is-inside-work-tree")
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "true"

    def test_git_root_matches_test_checkout(self):
        result = _git("rev-parse", "--show-toplevel")
        assert result.returncode == 0, result.stderr
        assert Path(result.stdout.strip()).resolve() == ROOT.resolve()

    def test_historical_v6_tags_present(self):
        shallow = _git("rev-parse", "--is-shallow-repository")
        assert shallow.returncode == 0, shallow.stderr
        tags = _git("tag", "-l", "v6*")
        assert tags.returncode == 0, tags.stderr
        names = [tag for tag in tags.stdout.splitlines() if tag]
        if shallow.stdout.strip() == "true" and not names:
            pytest.skip("Shallow checkout contains no v6* tags; repository owner: fetch full history/tags (e.g. git fetch --unshallow --tags) before rerunning.")
        assert len(names) >= 6, f"Expected >=6 historical v6* tags, got {len(names)}: {names}"
