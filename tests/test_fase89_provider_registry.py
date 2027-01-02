import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = "docs/115-fase89-provider-free-da-provare.md"
EXPECTED = {
    "malibu-provider": "shadow",
    "inferway-provider": "shadow",
    "freelm-pool": "blocked",
    "oneai-provider": "blocked",
    "janus-agent": "blocked",
    "prometheus-cli": "blocked",
    "opencode-console": "blocked",
    "apinex-provider": "excluded",
    "mforege-agent": "excluded",
}

class Fase89ProviderRegistry(unittest.TestCase):
    def test_p1_audit_keeps_freelm_blocked(self):
        from fangbridge.p1_gate import audit

        expected_finding = (
            "freelm: deve restare blocked finche' il gate pubblico non passa"
        )

        def audit_status(status):
            with tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                (root / "docs").mkdir()
                (root / "docs/98-fase73-p1-gate-registry.md").write_text(
                    "synthetic fixture\n", encoding="utf-8"
                )
                (root / "evals").mkdir()
                (root / "evals/p1-tasks.jsonl").write_text(
                    '{"id":"freelm-test-task","gate":"synthetic"}\n',
                    encoding="utf-8",
                )
                (root / "config/p1-examples").mkdir(parents=True)
                (root / "config/p1-examples/freelm.example").write_text(
                    "synthetic offline fixture\n", encoding="utf-8"
                )
                candidate = {
                    "id": "freelm",
                    "status": status,
                    "verdict": "blocked_pending_public_evidence",
                    "form": "synthetic",
                    "data_class": "public",
                    "gate": "synthetic offline gate",
                    "kill": "synthetic stop",
                    "example": "config/p1-examples/freelm.example",
                    "task": "freelm-test-task",
                }
                registry_path = root / "config/p1-gate-registry.json"
                registry_path.write_text(
                    json.dumps({"candidates": [candidate]}),
                    encoding="utf-8",
                )
                return audit(root)

        non_blocked_findings = audit_status("opt_in")
        self.assertIn(expected_finding, non_blocked_findings)

        blocked_findings = audit_status("blocked")
        self.assertNotIn(expected_finding, blocked_findings)

    def test_catalog_component_doc_gates(self):
        catalog = {e["id"]: e for e in json.loads(
            (ROOT / "config/tool-catalog.json").read_text())["entries"]}
        components = {c["id"]: c for c in json.loads(
            (ROOT / "config/component-state.json").read_text())["components"]}
        api = {e["id"]: e for e in json.loads(
            (ROOT / "config/api-matrix.json").read_text())["entries"]}
        p1 = {c["id"]: c for c in json.loads(
            (ROOT / "config/p1-gate-registry.json").read_text())["candidates"]}
        pins = json.loads((ROOT / "config/p1-pins.json").read_text())
        tasks = {
            task["id"]: task
            for task in (
                json.loads(line)
                for line in (ROOT / "evals/p1-tasks.jsonl").read_text().splitlines()
                if line.strip()
            )
        }
        coesione = (ROOT / "docs/COESIONE.md").read_text()
        registro = (ROOT / "docs/REGISTRO-SCARTI.md").read_text()
        self.assertTrue((ROOT / DOC).exists())
        for ident, state in EXPECTED.items():
            self.assertEqual(catalog[ident]["state"], state)
            self.assertEqual(components[ident]["state"], state)
            self.assertIn(catalog[ident]["doc"], (DOC, "docs/129-fase91-provider-free-shadow.md", "docs/133-fase95-retrieval-voice-code.md", "docs/186-inferway-eval-live-shadow.md", "docs/187-malibu-eval-live-shadow.md"))
            self.assertEqual(catalog[ident]["data_classes"], ["public"])
            self.assertIn(ident, coesione)
        for ident in ("malibu-provider", "inferway-provider"):
            self.assertIn("registrazione operator", catalog[ident]["gate"])
            self.assertIn("PUBLIC", catalog[ident]["gate"])
        self.assertIn("BLOCKED", catalog["freelm-pool"]["gate"])
        self.assertIn("A/B", catalog["freelm-pool"]["gate"])
        self.assertEqual(api["freelm"]["state"], "blocked")
        self.assertIn("BLOCKED", api["freelm"]["gate"])
        self.assertEqual(p1["freelm"]["status"], "blocked")
        self.assertEqual(p1["freelm"]["verdict"], "blocked_pending_public_evidence")
        self.assertEqual(p1["freelm"]["task"], "freelm-benchmark")
        self.assertEqual(pins["freelm"]["status"], "blocked")
        self.assertIn("BLOCKED", pins["freelm"]["gate"])
        self.assertIn("BLOCKED", tasks["freelm-benchmark"]["gate"])
        from fangbridge.p1_gate import BLOCKED_ONLY
        self.assertIn("freelm", BLOCKED_ONLY)
        self.assertIn("APInex", registro)
        self.assertIn("MForege", registro)

if __name__ == "__main__":
    unittest.main()
