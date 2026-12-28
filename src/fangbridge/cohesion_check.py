"""Fase76 — Drift check coesione docs/registry/profili (read-only).

Fonte unica stato componenti: config/component-state.json
(live/shadow/opt_in/blocked/excluded). Il check verifica: catalogo MCP
vs profili (esterni dichiarati, nessun excluded/deprecated in profili,
experimental solo dove dichiarato), numerazione docs univoca e
contigua 80-185, doc di ogni componente esistente e citato in
COESIONE.md con il suo stato, candidati P1 non installati salvo
semgrep/safedep/dbhub/playwright/arxiv/exa/firecrawl opt-in e
diffci/serena blocked Fase79-81, test Fasi71-81 presenti. Nessuna scrittura, nessuna rete.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

STATES = {"live", "shadow", "opt_in", "blocked", "excluded"}
# Server esterni legittimi fuori mcp-catalog.json (binari/servizi locali
# o hosted opt-in): dichiarati qui, non drift silenzioso.
EXTERNAL_SERVERS = {"Engram", "codebase-memory", "sys-core",
                    "llm-gateway", "fangbridge-meta-router", "context7",
                    "codebase-memory-subset"}  # Fase178 P1 shadow
EXPERIMENTAL_PROFILES = {"matematica", "metarouter"}  # Fase175 shadow
PHASE_TESTS = {
    71: "tests/test_fase71_transcript_recall.py",
    72: "tests/test_fase72_context_compression.py",
    73: "tests/test_fase73_p1_gate.py",
    74: "tests/test_fase74_quality_baseline.py",
    75: "tests/test_fase75_observability.py",
    76: "tests/test_fase76_cohesion.py",
    77: "tests/test_fase77_budget_policy.py",
    78: "tests/test_fase78_semgrep_safedep.py",
    79: "tests/test_fase79_diffci_dbhub.py",
    80: "tests/test_fase80_playwright_serena.py",
    81: "tests/test_fase81_public_research.py",
    82: "tests/test_fase82_discoverability.py",
    83: "tests/test_fase83_eval_cascade.py",
    84: "tests/test_fase84_prompt_v2.py",
    85: "tests/test_fase85_discovery_quality.py",
    86: "tests/test_fase86_launcher_contract.py",
    87: "tests/test_fase87_sandbox_quota.py",
    88: "tests/test_fase88_gap_check.py",
    89: "tests/test_fase89_provider_registry.py",
    90: "tests/test_fase90_peak_cost.py",
    146: "tests/test_fase146_p2_consolidamento.py",
    147: "tests/test_fase147_hermetic_ci.py",
    148: "tests/test_fase148_hermetic_coverage.py",
    149: "tests/test_fase149_dsh_shadow.py",
    150: "tests/test_fase150_real_use_outcome.py",
    152: "tests/test_fase152_aci_plan_git.py",
    156: "tests/test_fase156_session_pack.py",
    167: "tests/test_fase167_math_formal.py",
    168: "tests/test_fase168_172_capability_atlas.py",
    172: "tests/test_fase168_172_capability_atlas.py",
    175: "tests/test_fase175_metarouter.py",
    177: "tests/test_fase177_178_pacing_p1.py",
    178: "tests/test_fase177_178_pacing_p1.py",
    180: "tests/test_fase180_181_gateway_p2prep.py",
    181: "tests/test_fase180_181_gateway_p2prep.py",
    182: "tests/test_fase182_p2_card_skill.py",
    183: "tests/test_fase183_p3_mcp_shadow.py",
    185: "tests/test_fase185_manus_shadow.py",
}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_mcp_file(root: Path, name: str) -> tuple[Path, str]:
    """File MCP locale reale se presente, altrimenti esempio sanitizzato.

    mcp.json/mcp-catalog.json locali sono gitignored (possono contenere
    env/segreti): in checkout pulito/CI si usano config/examples/* con
    soli nomi/stati. Sul deployment personale il locale vince sempre,
    quindi il drift reale resta rilevato.
    """
    local = root / name
    if local.exists():
        return local, "local"
    return root / "config" / "examples" / name, "example"


def resolve_profiles_dir(root: Path) -> tuple[Path, str]:
    local = root / "mcp-profiles"
    if local.is_dir() and any(local.glob("*.json")):
        return local, "local"
    return root / "config" / "examples" / "mcp-profiles", "example"


def check(root: Path) -> dict[str, Any]:
    findings: list[str] = []
    catalog_path, catalog_source = resolve_mcp_file(root, "mcp-catalog.json")
    catalog = _load_json(catalog_path)["servers"]
    status_counts = Counter(v.get("_status") for v in catalog.values())
    profiles: dict[str, int] = {}
    profiles_dir, profiles_source = resolve_profiles_dir(root)
    for profile_path in sorted(profiles_dir.glob("*.json")):
        servers = _load_json(profile_path)["servers"]
        profiles[profile_path.stem] = len(servers)
        for name in servers:
            if name in EXTERNAL_SERVERS:
                continue
            entry = catalog.get(name)
            if entry is None:
                findings.append(
                    f"profilo {profile_path.stem}: {name} fuori catalogo "
                    "e non esterno dichiarato")
                continue
            status = entry.get("_status")
            if status in ("excluded", "deprecated"):
                findings.append(
                    f"profilo {profile_path.stem}: {name} {status} attivo")
            if status == "experimental" and \
                    profile_path.stem not in EXPERIMENTAL_PROFILES:
                findings.append(
                    f"profilo {profile_path.stem}: {name} experimental "
                    "fuori profilo dichiarato")
    runtime_path, runtime_source = resolve_mcp_file(root, "mcp.json")
    runtime = _load_json(runtime_path)["servers"]
    if set(runtime) != {"codebase-memory", "Engram", "fangbridge-contract"}:
        findings.append(f"mcp.json core-lite drift: {sorted(runtime)}")
    numbered: dict[int, list[str]] = {}
    for doc in (root / "docs").glob("[0-9]*.md"):
        match = re.match(r"(\d+)-", doc.name)
        if match:
            numbered.setdefault(int(match.group(1)), []).append(doc.name)
    for number, names in sorted(numbered.items()):
        if len(names) > 1:
            findings.append(f"docs numero {number} duplicato: {names}")
    for number in range(80, 186):
        if number not in numbered:
            findings.append(f"docs numero {number} mancante (80-185 attesi)")
    state = _load_json(root / "config/component-state.json")
    coesione = (root / "docs/COESIONE.md").read_text(encoding="utf-8")
    components = state.get("components", [])
    ids = [c.get("id") for c in components]
    if len(ids) != len(set(ids)):
        findings.append("component-state id duplicati")
    for comp in components:
        if comp.get("state") not in STATES:
            findings.append(f"{comp.get('id')}: stato non ammesso")
        if not (root / str(comp.get("doc", ""))).exists():
            findings.append(f"{comp.get('id')}: doc {comp.get('doc')} assente")
        if comp.get("id") not in coesione:
            findings.append(f"{comp.get('id')}: assente da COESIONE.md")
    if (root / "AUTOANALISI-PROFONDA-CODEWHALE-REPORT.md").exists():
        findings.append("report autoanalisi duplicato in repo root: "
                        "path unico ~/Downloads")
    p1 = _load_json(root / "config/p1-gate-registry.json")
    for cand in p1.get("candidates", []):
        if cand.get("id") in ("semgrep", "safedep-vet", "dbhub",
                              "diffci", "playwright", "serena",
                              "arxiv", "exa", "firecrawl",
                              "jscpd", "markitdown", "freelm", "kokoro"):
            if cand.get("status") not in ("opt_in", "blocked"):
                findings.append(f"P1 {cand.get('id')}: status "
                                f"{cand.get('status')}")
        elif not str(cand.get("status", "")).startswith("not_"):
            findings.append(f"P1 {cand.get('id')}: status {cand.get('status')}")
    for phase, rel in PHASE_TESTS.items():
        if not (root / rel).exists():
            findings.append(f"Fase{phase}: test {rel} assente")

    # Fase82 discoverability/coesione istruzioni
    try:
        from fangbridge.discoverability import audit as discover_audit
        da = discover_audit(root)
        findings.extend(f"discoverability: {f}" for f in da["findings"])
    except Exception as exc:  # audit deve fallire visibile, non silenzioso
        findings.append(f"discoverability audit error: {exc}")
    cfg = Path.home() / ".codewhale" / "config.toml"
    if cfg.exists():
        try:
            import tomllib
            instructions = tomllib.loads(cfg.read_text(encoding="utf-8")).get("instructions", [])
            if instructions != ["~/.deepseek/instructions/fangbridge-core.md"]:
                findings.append(f"CodeWhale instructions drift: {instructions}")
        except Exception as exc:
            findings.append(f"CodeWhale config parse: {exc}")
    return {
        "catalog_total": len(catalog),
        "catalog_status": dict(sorted(
            (str(k), v) for k, v in status_counts.items())),
        "profiles": profiles,
        "runtime_core_lite": sorted(runtime),
        "mcp_sources": {"catalog": catalog_source,
                        "profiles": profiles_source,
                        "runtime": runtime_source},
        "components": {c["id"]: c["state"] for c in components},
        "docs_numbered": sorted(numbered),
        "findings": findings,
        "ok": not findings,
    }
