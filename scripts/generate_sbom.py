#!/usr/bin/env python3
"""Genera SBOM CycloneDX deterministico + provenance L1 locale (Fase 40, ADR 0010).

Stdlib-only, nessuna installazione, nessuna rete. Sorgente dei
componenti: requirements.lock (pin + hash, generato da pyproject).
Output canonico: sbom.json in root (deterministico: stessa lock,
stesso file; niente timestamp). Provenance L1 locale non firmata:
docs/provenance-l1.json con commit, builder, timestamp, hash.

Uso:
    python3 scripts/generate_sbom.py           # scrive SBOM + provenance
    python3 scripts/generate_sbom.py --check   # exit 1 se sbom.json non e' aggiornato
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCK = ROOT / "requirements.lock"
PYPROJECT = ROOT / "pyproject.toml"
SBOM = ROOT / "sbom.json"
PROVENANCE = ROOT / "docs" / "provenance-l1.json"

_PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\\\s]+)")
_HASH = re.compile(r"--hash=sha256:([0-9a-f]{64})")
_VERSION = re.compile(r'^version\s*=\s*"([^"]+)"', re.M)


def parse_lock(text: str) -> list[dict]:
    """Componenti CycloneDX da requirements.lock (pin + hash sha256)."""
    components: dict[str, dict] = {}
    current: dict | None = None
    for line in text.splitlines():
        pin = _PIN.match(line)
        if pin:
            name, version = pin.group(1), pin.group(2)
            current = {
                "type": "library",
                "name": name,
                "version": version,
                "purl": f"pkg:pypi/{name.lower()}@{version}",
                "hashes": [],
            }
            components[name.lower()] = current
        elif current is not None:
            for digest in _HASH.findall(line):
                entry = {"alg": "SHA-256", "content": digest}
                if entry not in current["hashes"]:
                    current["hashes"].append(entry)
    result = [components[k] for k in sorted(components)]
    for comp in result:
        comp["hashes"].sort(key=lambda h: h["content"])
        if not comp["hashes"]:
            del comp["hashes"]
    return result


def project_version() -> str:
    match = _VERSION.search(PYPROJECT.read_text(encoding="utf-8"))
    return match.group(1) if match else "0.0.0"


def build_sbom() -> dict:
    components = parse_lock(LOCK.read_text(encoding="utf-8"))
    serial = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(components, sort_keys=True))
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{serial}",
        "version": 1,
        "metadata": {
            "tools": [{"vendor": "FangBridge", "name": "generate_sbom.py", "version": "1.0"}],
            "component": {
                "type": "application",
                "name": "fangbridge",
                "version": project_version(),
            },
            "properties": [
                {"name": "fangbridge:sbom-source", "value": "requirements.lock"},
                {"name": "fangbridge:deterministic", "value": "true"},
            ],
        },
        "components": components,
    }


def render_sbom() -> bytes:
    return (json.dumps(build_sbom(), indent=2, sort_keys=True) + "\n").encode()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(*args: str) -> str:
    try:
        out = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=15
        )
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def build_provenance(sbom_bytes: bytes) -> dict:
    """Provenance L1 locale (in-toto/SLSA shape, non firmata, no Rekor)."""
    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": "sbom.json", "digest": {"sha256": _sha256(sbom_bytes)}}],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "buildType": "fangbridge:scripts/generate_sbom.py",
                "externalParameters": {
                    "git_commit": _git("rev-parse", "HEAD"),
                    "git_dirty": bool(_git("status", "--porcelain")),
                    "level": "SLSA Build L1 (locale, non firmata)",
                },
                "resolvedDependencies": [
                    {
                        "uri": "requirements.lock",
                        "digest": {"sha256": _sha256(LOCK.read_bytes())},
                    },
                    {
                        "uri": "pyproject.toml",
                        "digest": {"sha256": _sha256(PYPROJECT.read_bytes())},
                    },
                ],
            },
            "runDetails": {
                "builder": {"id": "fangbridge-local (local-host, utente)"},
                "metadata": {
                    "invocationId": str(uuid.uuid4()),
                    "startedOn": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                },
            },
        },
        "fangbridge:note": (
            "Provenance L1 locale: registro interno di commit/hash, "
            "nessuna firma sigstore, nessun log pubblico Rekor (ADR 0010)."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="exit 1 se sbom.json differisce dalla rigenerazione")
    parser.add_argument("--no-provenance", action="store_true",
                        help="scrivi solo sbom.json")
    args = parser.parse_args(argv)
    sbom_bytes = render_sbom()
    if args.check:
        current = SBOM.read_bytes() if SBOM.exists() else b""
        if current != sbom_bytes:
            print("sbom.json non aggiornato: eseguire scripts/generate_sbom.py",
                  file=sys.stderr)
            return 1
        print("sbom.json aggiornato (deterministico da requirements.lock)")
        return 0
    SBOM.write_bytes(sbom_bytes)
    print(f"sbom.json scritto: {len(sbom_bytes)} byte, "
          f"{len(build_sbom()['components'])} componenti")
    if not args.no_provenance:
        PROVENANCE.write_text(
            json.dumps(build_provenance(sbom_bytes), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print("docs/provenance-l1.json scritto (L1 locale, non firmata)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
