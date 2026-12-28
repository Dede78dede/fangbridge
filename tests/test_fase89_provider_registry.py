import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = "docs/115-fase89-provider-free-da-provare.md"
EXPECTED = {
    "malibu-provider": "shadow",
    "inferway-provider": "shadow",
    "freelm-pool": "opt_in",
    "oneai-provider": "blocked",
    "janus-agent": "blocked",
    "prometheus-cli": "blocked",
    "opencode-console": "blocked",
    "apinex-provider": "excluded",
    "mforege-agent": "excluded",
}

class Fase89ProviderRegistry(unittest.TestCase):
    def test_catalog_component_doc_gates(self):
        catalog = {e["id"]: e for e in json.loads(
            (ROOT / "config/tool-catalog.json").read_text())["entries"]}
        components = {c["id"]: c for c in json.loads(
            (ROOT / "config/component-state.json").read_text())["components"]}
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
        self.assertIn("A/B", catalog["freelm-pool"]["gate"])
        self.assertIn("APInex", registro)
        self.assertIn("MForege", registro)

if __name__ == "__main__":
    unittest.main()
