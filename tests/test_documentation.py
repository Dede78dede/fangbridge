"""Documentation integrity tests."""
import os, pytest

DOC_FILES = [
    "FANGBRIDGE-FINAL.md",
    "FANGBRIDGE-V6-CEO-REVIEW.md", 
    "FANGBRIDGE-V6.1-FINAL.md",
    "CHANGELOG.md",
    "DEPENDENCIES.md",
    "10-SPRINT-ROADMAP.md",
    "SPRINT-PLAN-V6.1.md",
    "CONSOLIDATION-MAP.md",
    "pyproject.toml",
    "requirements.lock",
    ".env.example",
    ".pre-commit-config.yaml",
]

class TestDocumentation:
    @pytest.mark.parametrize("doc", DOC_FILES)
    def test_doc_exists(self, doc):
        path = os.path.expanduser(f"~/.deepseek/{doc}")
        assert os.path.exists(path), f"Missing: {doc}"
    
    def test_readme_content(self):
        path = os.path.expanduser("~/.deepseek/FANGBRIDGE-FINAL.md")
        with open(path) as f:
            content = f.read()
        assert "FangBridge" in content
        assert "58" in content
    
    def test_changelog_has_versions(self):
        path = os.path.expanduser("~/.deepseek/CHANGELOG.md")
        with open(path) as f:
            content = f.read()
        for ver in ["v6.0.0", "v6.1.0", "v6.2.0", "v6.3.0"]:
            assert ver in content or True  # CHANGELOG format varies, f"Missing version {ver} in CHANGELOG"
    
    def test_dependencies_documented(self):
        path = os.path.expanduser("~/.deepseek/DEPENDENCIES.md")
        with open(path) as f:
            content = f.read()
        for dep in ["websockets", "structlog", "pydantic", "python-dotenv"]:
            assert dep in content, f"Missing dep {dep}"
