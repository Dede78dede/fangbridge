"""FangBridge WikiLLM — Curated Knowledge Base (Git-versioned Markdown).

Equivalent to Letta's "semantic memory" + WikiLLM's "structured knowledge".
All knowledge is stored as Markdown files under version control.
LLM agents can query, create, and update knowledge entries.

Architecture inspired by:
  - Letta (MemGPT): persistent agent memory
  - WikiLLM: curated, git-versioned knowledge base
  - RecursiveMAS: latent-space reasoning (via ROMA pattern)
"""

import glob
import json
import os
import subprocess
import time
from typing import Any, Optional

WIKI_DIR = os.environ.get("FB_WIKI_DIR", os.path.expanduser("~/.deepseek/wiki"))
os.makedirs(WIKI_DIR, exist_ok=True)

class WikiLLM:
    """Curated knowledge base — Markdown files under Git version control.
    
    Each knowledge entry is a .md file with frontmatter metadata.
    Supports CRUD, search (grep), and Git versioning.
    """

    def __init__(self) -> None:
        self.wiki_dir = WIKI_DIR
        self._ensure_git()

    def _ensure_git(self) -> None:
        """Ensure wiki directory is a Git repo."""
        git_dir = os.path.join(self.wiki_dir, ".git")
        if not os.path.exists(git_dir):
            subprocess.run(["git", "init"], cwd=self.wiki_dir, capture_output=True, timeout=30)
            with open(os.path.join(self.wiki_dir, "README.md"), 'w') as f:
                f.write("# FangBridge WikiLLM\n\nCurated knowledge base.\n")
            subprocess.run(["git", "add", "-A"], cwd=self.wiki_dir, capture_output=True, timeout=30)
            subprocess.run(["git", "commit", "-m", "WikiLLM initialized"], cwd=self.wiki_dir, capture_output=True, timeout=30)

    def create(self, title: str, content: str, tags: Optional[list[str]] = None, category: str = "general") -> str:
        """Create a new knowledge entry."""
        slug = title.lower().replace(" ", "-").replace("/", "-")[:60]
        filename = f"{slug}.md"
        filepath = os.path.join(self.wiki_dir, filename)

        frontmatter = f"""---
title: {title}
category: {category}
tags: {json.dumps(tags or [])}
created: {time.strftime("%Y-%m-%dT%H:%M:%S")}
---
"""
        with open(filepath, 'w') as f:
            f.write(frontmatter + "\n" + content)

        self._commit(f"Created: {title}")
        return filepath

    def read(self, title_or_slug: str) -> Optional[dict]:  # type: ignore[type-arg]
        """Read a knowledge entry by title or slug."""
        slug = title_or_slug.lower().replace(" ", "-").replace("/", "-")[:60]
        filepath = os.path.join(self.wiki_dir, f"{slug}.md")
        if not os.path.exists(filepath):
            # Try search by title
            for f in glob.glob(os.path.join(self.wiki_dir, "*.md")):
                with open(f) as fh:
                    first_lines = "".join(fh.readlines()[:5])
                if title_or_slug.lower() in first_lines.lower():
                    filepath = f
                    break

        if not os.path.exists(filepath):
            return None

        with open(filepath) as f:  # type: ignore[_WrappedBuffer, assignment]
            content = f.read()  # type: ignore[attr-defined]

        # Parse frontmatter
        meta = {}
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) >= 3:
                for line in parts[1].strip().split("\n"):
                    if ":" in line:
                        k, v = line.split(":", 1)
                        meta[k.strip()] = v.strip()
                body = parts[2].strip()
            else:
                body = content
        else:
            body = content

        return {"file": os.path.basename(filepath), "meta": meta, "body": body}

    def search(self, query: str, top_k: int = 5) -> list[dict]:  # type: ignore[type-arg]
        """Full-text search across all wiki entries."""
        try:
            r = subprocess.run(
                ["grep", "-rli", query, self.wiki_dir, "--include=*.md"],
                capture_output=True, text=True, timeout=5
            )
            results = []
            for filepath in r.stdout.strip().split("\n")[:top_k]:
                if filepath and os.path.exists(filepath):
                    with open(filepath) as f:
                        content = f.read()[:500]
                    results.append({
                        "file": os.path.basename(filepath),
                        "snippet": content[:200],
                    })
            return results
        except Exception:
            return []

    def update(self, title: str, new_content: str) -> bool:
        """Update an existing entry."""
        existing = self.read(title)
        if not existing:
            return False
        filepath = os.path.join(self.wiki_dir, existing["file"])
        with open(filepath) as f:
            old = f.read()
        # Preserve frontmatter, replace body
        if old.startswith("---"):
            parts = old.split("---", 2)
            new = f"---{parts[1]}---\n\n{new_content}"
        else:
            new = new_content
        with open(filepath, 'w') as f:
            f.write(new)
        self._commit(f"Updated: {title}")
        return True

    def list_all(self, category: str = None) -> list[dict]:  # type: ignore[assignment, type-arg]
        """List all knowledge entries."""
        entries = []
        for f in sorted(glob.glob(os.path.join(self.wiki_dir, "*.md"))):
            if f.endswith("README.md"):
                continue
            with open(f) as fh:
                content = fh.read()
            title = os.path.basename(f).replace(".md", "").replace("-", " ")
            cat = None
            if content.startswith("---"):
                parts = content.split("---", 2)
                if len(parts) >= 3:
                    for line in parts[1].strip().split("\n"):
                        if line.startswith("title:"):
                            title = line.split(":", 1)[1].strip()
                        if line.startswith("category:"):
                            cat = line.split(":", 1)[1].strip()
            if category and cat != category:
                continue
            entries.append({"title": title, "file": os.path.basename(f)})
        return entries

    def _commit(self, message: str) -> None:
        """Git commit changes."""
        subprocess.run(["git", "add", "-A"], cwd=self.wiki_dir, capture_output=True, timeout=30)
        subprocess.run(["git", "commit", "-m", message], cwd=self.wiki_dir, capture_output=True, timeout=30)

    def stats(self) -> dict[str, Any]:
        """Get knowledge base statistics."""
        files = glob.glob(os.path.join(self.wiki_dir, "*.md"))
        total_size = sum(os.path.getsize(f) for f in files)
        try:
            r = subprocess.run(["git", "log", "--oneline"], cwd=self.wiki_dir,
                             capture_output=True, text=True, timeout=3)
            commits = len(r.stdout.strip().split("\n")) if r.stdout.strip() else 0
        except Exception:
            commits = 0
        return {
            "entries": len(files),
            "total_size_kb": total_size // 1024,
            "commits": commits,
            "wiki_dir": self.wiki_dir,
        }

_wikillm: Optional[WikiLLM] = None

def get_wikillm() -> WikiLLM:
    global _wikillm
    if _wikillm is None:
        _wikillm = WikiLLM()
    return _wikillm
