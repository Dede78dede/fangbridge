"""vNext R8: synthetic backup/restore drill (never touches real data).

Creates synthetic config/ledger/skill-lock files in a sandbox, archives
them with a SHA256 manifest (mode 600), restores into a second sandbox
with path-traversal refusal, and verifies hashes.  Real backup/restore of
operator's data stays a gated operation with its own backup/rollback.
"""
from __future__ import annotations

import hashlib
import json
import os
import tarfile
import tempfile
from pathlib import Path
from typing import Any

SYNTHETIC: dict[str, str] = {
    "config/component-state.json": '{"components":[{"id":"synthetic","state":"live"}]}',
    "state/ledger.json": '{"calls":3,"outcome":"ok"}',
    "skills/lock.json": '{"skills":["synthetic"],"version":1}',
    "memory/notes.txt": "synthetic restore drill, no personal data\n",
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def create_backup(source: Path, archive: Path) -> dict[str, Any]:
    manifest: dict[str, str] = {}
    for path in sorted(source.rglob("*")):
        if path.is_file():
            manifest[str(path.relative_to(source))] = _sha256(path.read_bytes())
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "w:gz") as tar:
        for rel in manifest:
            tar.add(source / rel, arcname=rel)
        info = tarfile.TarInfo("MANIFEST.json")
        payload = json.dumps(manifest, sort_keys=True).encode()
        info.size = len(payload)
        import io
        tar.addfile(info, io.BytesIO(payload))
    os.chmod(archive, 0o600)
    return {"archive": str(archive), "files": manifest,
            "archive_sha256": _sha256(archive.read_bytes())}


def restore_backup(archive: Path, dest: Path) -> dict[str, Any]:
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        for member in members:
            target = (dest / member.name).resolve()
            if dest_resolved not in target.parents and target != dest_resolved:
                raise ValueError(f"path traversal refused: {member.name}")
            if member.issym() or member.islnk():
                raise ValueError(f"link refused: {member.name}")
        tar.extractall(dest, filter="data")
    manifest = json.loads((dest / "MANIFEST.json").read_text())
    verified: dict[str, bool] = {}
    for rel, digest in manifest.items():
        path = dest / rel
        verified[rel] = path.is_file() and _sha256(path.read_bytes()) == digest
    return {"restored": str(dest), "verified": verified,
            "ok": all(verified.values()) and bool(verified)}


def run_drill(root: Path | None = None) -> dict[str, Any]:
    """Full synthetic drill; sandbox under root or a temp dir."""
    if root is None:
        with tempfile.TemporaryDirectory(prefix="fang-restore-drill-") as td:
            return run_drill(Path(td))
    source = root / "source"
    for rel, content in SYNTHETIC.items():
        path = source / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    backup = create_backup(source, root / "backup.tar.gz")
    restored = restore_backup(root / "backup.tar.gz", root / "restored")
    return {"schema": "fangbridge.restore-drill/1", "synthetic": True,
            "real_data_touched": False, "backup": backup,
            "restore": restored, "ok": bool(restored["ok"])}
