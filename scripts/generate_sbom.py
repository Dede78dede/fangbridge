#!/usr/bin/env python3
"""Genera SBOM CycloneDX deterministico completo + provenance L1 locale.

Stdlib-only, nessuna installazione, nessuna rete. Componenti da tutte le
superfici dichiarate nel repository (Fase228, sync pubblico curato):

- ``requirements.lock``: runtime (vuoto per scelta, stdlib-only);
- ``requirements-dev.lock``: dev/test, scope optional;
- ``pyproject.toml`` optional-dependencies: extras opt-in (range, non pin);
- ``rust-dbus-bridge/Cargo.lock``: crate Rust (escluso il pacchetto proprio);
- ``src/fangbridge/webui/static/htmx.min.js``: unico vendored, licenza 0BSD;
- ``.github/workflows/*.yml``: GitHub Actions pinnate a SHA;
- ``lean-minimal/lean-toolchain``: toolchain Lean referenziata.

Le licenze sono dichiarate solo dove verificate nel repository o upstream
(htmx 0BSD); per gli altri componenti la licenza resta quella upstream del
pacchetto, non inventata qui. Output canonico: ``sbom.json`` deterministico
(stesse sorgenti, stesso file; niente timestamp). Provenance L1 locale non
firmata: ``docs/provenance-l1.json``.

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
import tomllib
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCK = ROOT / "requirements.lock"
DEV_LOCK = ROOT / "requirements-dev.lock"
PYPROJECT = ROOT / "pyproject.toml"
CARGO_LOCK = ROOT / "rust-dbus-bridge" / "Cargo.lock"
HTMX = ROOT / "src" / "fangbridge" / "webui" / "static" / "htmx.min.js"
WORKFLOWS = ROOT / ".github" / "workflows"
LEAN_TOOLCHAIN = ROOT / "lean-minimal" / "lean-toolchain"
SBOM = ROOT / "sbom.json"
PROVENANCE = ROOT / "docs" / "provenance-l1.json"

_PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\\\s]+)")
_HASH = re.compile(r"--hash=sha256:([0-9a-f]{64})")
_VERSION = re.compile(r'^version\s*=\s*"([^"]+)"', re.M)
_REQ_NAME = re.compile(r"^([A-Za-z0-9_.-]+)\s*(.*)$")
_USES = re.compile(r"uses:\s*([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)@([0-9a-f]{40})")
_HTMX_VERSION = re.compile(r'version:"([^"]+)"')

SOURCE_FILES = [
    "requirements.lock",
    "requirements-dev.lock",
    "pyproject.toml",
    "rust-dbus-bridge/Cargo.lock",
    "src/fangbridge/webui/static/htmx.min.js",
    "lean-minimal/lean-toolchain",
]


def _prop(name: str, value: str) -> dict:
    return {"name": name, "value": value}


def _add_prop(comp: dict, name: str, value: str) -> None:
    props = comp.setdefault("properties", [])
    entry = _prop(name, value)
    if entry not in props:
        props.append(entry)
        props.sort(key=lambda p: (p["name"], p["value"]))


def parse_lock(text: str, scope: str = "required", source: str = "requirements.lock") -> list[dict]:
    """Componenti CycloneDX da un lock pip (pin + hash sha256)."""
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
                "scope": scope,
                "purl": f"pkg:pypi/{name.lower()}@{version}",
                "hashes": [],
                "properties": [_prop("fangbridge:source", source)],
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


def parse_extras(pyproject_text: str) -> list[dict]:
    """Extras opt-in da pyproject: range dichiarati, mai pin inventati."""
    data = tomllib.loads(pyproject_text)
    extras = data.get("project", {}).get("optional-dependencies", {})
    components: dict[str, dict] = {}
    for extra in sorted(extras):
        for req in extras[extra]:
            match = _REQ_NAME.match(req.strip())
            if not match:
                continue
            name, spec = match.group(1), match.group(2).strip()
            key = name.lower()
            comp = components.get(key)
            if comp is None:
                comp = {
                    "type": "library",
                    "name": name,
                    "scope": "optional",
                    "purl": f"pkg:pypi/{key}",
                    "properties": [],
                }
                components[key] = comp
            _add_prop(comp, "fangbridge:extra", extra)
            if spec:
                _add_prop(comp, "fangbridge:requirement", f"{name}{spec}")
            _add_prop(comp, "fangbridge:source", "pyproject.toml")
    return [components[k] for k in sorted(components)]


def parse_cargo_lock(text: str) -> list[dict]:
    """Crate da Cargo.lock, escluso il pacchetto proprio del bridge."""
    data = tomllib.loads(text)
    result = []
    for pkg in data.get("package", []):
        if pkg.get("name") == "fangbridge-rust-bridge":
            continue
        comp = {
            "type": "library",
            "name": pkg["name"],
            "version": pkg["version"],
            "scope": "optional",
            "purl": f"pkg:cargo/{pkg['name']}@{pkg['version']}",
            "properties": [_prop("fangbridge:source", "rust-dbus-bridge/Cargo.lock")],
        }
        if pkg.get("checksum"):
            comp["hashes"] = [{"alg": "SHA-256", "content": pkg["checksum"]}]
        result.append(comp)
    return sorted(result, key=lambda c: c["name"])


def htmx_component() -> dict | None:
    """Unico vendored: htmx minificato, versione dal file, licenza 0BSD."""
    if not HTMX.exists():
        return None
    raw = HTMX.read_bytes()
    match = _HTMX_VERSION.search(raw.decode("utf-8", errors="replace"))
    version = match.group(1) if match else "unknown"
    return {
        "type": "library",
        "name": "htmx",
        "version": version,
        "scope": "required",
        "purl": f"pkg:generic/htmx@{version}",
        "licenses": [{"license": {"id": "0BSD"}}],
        "hashes": [{"alg": "SHA-256", "content": hashlib.sha256(raw).hexdigest()}],
        "externalReferences": [
            {"type": "website", "url": "https://htmx.org"},
            {"type": "vcs", "url": "https://github.com/bigskysoftware/htmx"},
        ],
        "properties": [
            _prop("fangbridge:source", "src/fangbridge/webui/static/htmx.min.js"),
            _prop("fangbridge:vendored", "true"),
        ],
    }


def actions_components() -> list[dict]:
    """GitHub Actions pinnate a SHA nei workflow."""
    seen: dict[str, dict] = {}
    if WORKFLOWS.is_dir():
        for wf in sorted(WORKFLOWS.glob("*.yml")):
            for owner, repo, sha in _USES.findall(wf.read_text(encoding="utf-8")):
                key = f"{owner}/{repo}@{sha}"
                seen[key] = {
                    "type": "library",
                    "group": owner,
                    "name": repo,
                    "version": sha,
                    "scope": "optional",
                    "purl": f"pkg:github/{owner}/{repo}@{sha}",
                    "properties": [
                        _prop("fangbridge:source", f".github/workflows/{wf.name}"),
                        _prop("fangbridge:scope", "ci"),
                    ],
                }
    return [seen[k] for k in sorted(seen)]


def lean_component() -> dict | None:
    if not LEAN_TOOLCHAIN.exists():
        return None
    toolchain = LEAN_TOOLCHAIN.read_text(encoding="utf-8").strip()
    return {
        "type": "library",
        "name": "lean4-toolchain",
        "version": toolchain,
        "scope": "optional",
        "properties": [
            _prop("fangbridge:source", "lean-minimal/lean-toolchain"),
            _prop("fangbridge:scope", "toolchain"),
        ],
    }


def _merge_pypi(components: list[dict]) -> list[dict]:
    """Unisce componenti PyPI omonimi (runtime/dev/extras) senza duplicati."""
    merged: dict[str, dict] = {}
    others: list[dict] = []
    for comp in components:
        if not comp.get("purl", "").startswith("pkg:pypi/"):
            others.append(comp)
            continue
        key = comp["name"].lower()
        base = merged.get(key)
        if base is None:
            merged[key] = comp
            continue
        # Il pin esatto (lock) vince sul range (extras); scope required vince.
        if "version" not in base and "version" in comp:
            base["version"] = comp["version"]
            base["purl"] = comp["purl"]
        if comp.get("scope") == "required":
            base["scope"] = "required"
        for digest in comp.get("hashes", []):
            hashes = base.setdefault("hashes", [])
            if digest not in hashes:
                hashes.append(digest)
        for prop in comp.get("properties", []):
            _add_prop(base, prop["name"], prop["value"])
    result = list(merged.values()) + others
    for comp in result:
        if comp.get("hashes"):
            comp["hashes"].sort(key=lambda h: h["content"])
    return sorted(
        result,
        key=lambda c: (c.get("purl", ""), c["name"].lower(), c.get("version", "")),
    )


def collect_components() -> list[dict]:
    components: list[dict] = []
    if LOCK.exists():
        components += parse_lock(LOCK.read_text(encoding="utf-8"))
    if DEV_LOCK.exists():
        components += parse_lock(
            DEV_LOCK.read_text(encoding="utf-8"),
            scope="optional",
            source="requirements-dev.lock",
        )
        for comp in components:
            if any(
                p["value"] == "requirements-dev.lock"
                for p in comp.get("properties", [])
            ):
                _add_prop(comp, "fangbridge:scope", "dev")
    if PYPROJECT.exists():
        components += parse_extras(PYPROJECT.read_text(encoding="utf-8"))
    if CARGO_LOCK.exists():
        components += parse_cargo_lock(CARGO_LOCK.read_text(encoding="utf-8"))
    htmx = htmx_component()
    if htmx:
        components.append(htmx)
    components += actions_components()
    lean = lean_component()
    if lean:
        components.append(lean)
    return _merge_pypi(components)


def project_version() -> str:
    match = _VERSION.search(PYPROJECT.read_text(encoding="utf-8"))
    return match.group(1) if match else "0.0.0"


def build_sbom() -> dict:
    components = collect_components()
    serial = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(components, sort_keys=True))
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{serial}",
        "version": 1,
        "metadata": {
            "tools": [{"vendor": "FangBridge", "name": "generate_sbom.py", "version": "2.0"}],
            "component": {
                "type": "application",
                "name": "fangbridge",
                "version": project_version(),
            },
            "properties": [
                {"name": "fangbridge:sbom-source", "value": ",".join(SOURCE_FILES)},
                {"name": "fangbridge:sbom-scope", "value": "runtime+dev+extras+rust+vendored+ci+toolchain"},
                {"name": "fangbridge:runtime-dependencies", "value": "none (stdlib-only)"},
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
    resolved = []
    for rel in SOURCE_FILES:
        path = ROOT / rel
        if path.exists():
            resolved.append(
                {"uri": rel, "digest": {"sha256": _sha256(path.read_bytes())}}
            )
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
                "resolvedDependencies": resolved,
            },
            "runDetails": {
                "builder": {"id": "fangbridge-local"},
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
        print("sbom.json aggiornato (deterministico, SBOM completo Fase228)")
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
