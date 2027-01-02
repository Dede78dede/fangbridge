"""Documentation integrity tests for the public checkout."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOC_FILES = [
    "README.md", "docs/PROJECT.md", "docs/ARCHITECTURE.md", "docs/CATALOG-STATUS.md",
    "CHANGELOG.md", ".env.example",
    "SECURITY.md", "LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md", "CONTRIBUTING.md",
]


class TestDocumentation:
    @pytest.mark.parametrize("doc", DOC_FILES)
    def test_public_document_exists(self, doc):
        assert (ROOT / doc).is_file(), f"Missing public file: {doc}"

    def test_readme_identifies_public_project(self):
        content = (ROOT / "README.md").read_text(encoding="utf-8")
        assert content.startswith("# FangBridge")
        assert "src/fangbridge" in content

    def test_readme_local_links_resolve(self):
        content = (ROOT / "README.md").read_text(encoding="utf-8")
        broken = []
        for target in re.findall(r"(?<!!)\[[^\]]+\]\(([^)]+)\)", content):
            target = target.strip().split("#", 1)[0]
            if not target or "://" in target or target.startswith(("mailto:", "#")):
                continue
            if not (ROOT / target).exists():
                broken.append(target)
        assert not broken, f"Broken local README links: {broken}"

    def test_readme_quickstart_documents_public_prerequisites_and_offline_command(self):
        content = (ROOT / "README.md").read_text(encoding="utf-8")
        section = re.search(
            r"^## Quick start\s*$\n(?P<body>.*?)(?=^## |\Z)",
            content,
            re.MULTILINE | re.DOTALL,
        )
        assert section is not None
        body = section.group("body")
        assert "Requires Python 3.12+" in body
        assert (ROOT / "requirements-dev.lock").is_file()
        command_block = re.search(r"```bash\s*\n(?P<commands>.*?)\n```", body, re.DOTALL)
        assert command_block is not None
        commands = command_block.group("commands")
        assert "python -m pip install -r requirements-dev.lock" in commands
        assert "python -m pytest tests/ -q -rxX -p no:cacheprovider" in commands
        assert 'unset FANGBRIDGE_RUN_NETWORK_INTEGRATION FANGBRIDGE_RUN_PROVIDER_INTEGRATION' in commands
        assert 'HOME="$tmp_home"' in commands
        assert "FANGBRIDGE_RUN_NETWORK_INTEGRATION=1" not in commands
        assert "FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1" not in commands

    def test_historical_project_doc_points_to_current_public_sources(self):
        content = (ROOT / "docs/PROJECT.md").read_text(encoding="utf-8")
        assert "Documento storico" in content
        assert "../README.md#quick-start" in content
        assert "ARCHITECTURE.md" in content and "CATALOG-STATUS.md" in content

    def test_changelog_has_unreleased_sections(self):
        content = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        assert content.startswith("# Changelog")
        assert "## Unreleased" in content
