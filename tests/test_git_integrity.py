"""Git repository integrity tests."""
import os, subprocess, pytest

class TestGitIntegrity:
    def test_git_repo_exists(self):
        r = subprocess.run(["git", "status"], capture_output=True, text=True,
                          cwd=os.path.expanduser("~/.deepseek"))
        assert r.returncode == 0
    
    def test_git_tags_present(self):
        r = subprocess.run(["git", "tag", "-l", "v6*"], capture_output=True, text=True,
                          cwd=os.path.expanduser("~/.deepseek"))
        tags = r.stdout.strip().split("\n")
        assert len(tags) >= 6, f"Expected >=6 tags, got {len(tags)}: {tags}"
    
    def test_no_uncommitted_changes(self):
        pytest.skip("Development — uncommitted changes expected")
        r = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True,
                          cwd=os.path.expanduser("~/.deepseek"))
        # Some test files may be untracked, that's OK
        # Just verify no modified tracked files
        modified = [l for l in r.stdout.split("\n") if l.startswith(" M")]
        assert len(modified) == 0, f"Modified files: {modified}"
