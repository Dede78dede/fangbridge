import json
from pathlib import Path
from fangbridge.provider_shadow import PROVIDERS, status
ROOT=Path(__file__).resolve().parents[1]
def test_baseten_shadow_doc_catalog_component():
    cat={e["id"]:e for e in json.loads((ROOT/"config/tool-catalog.json").read_text())["entries"]}
    comp={c["id"]:c for c in json.loads((ROOT/"config/component-state.json").read_text())["components"]}
    assert cat["baseten-provider"]["state"]=="shadow"
    assert comp["baseten-provider"]["state"]=="shadow"
    assert cat["baseten-provider"]["data_classes"]==["public"]
    assert PROVIDERS["baseten"]["base_url"]=="https://inference.baseten.co/v1"
    assert status({"BASETEN_API_KEY"})["providers"]["baseten"]["key_present"] is True
    doc=(ROOT/"docs/189-baseten-eval-live-shadow.md").read_text()
    for needle in ("26 modelli","1.104","Tool calling","Streaming","PUBLIC only","Model APIs only","Enforce budget","secrets.env"):
        assert needle in doc
    assert "Fase189 Baseten" in (ROOT/"docs/COESIONE.md").read_text()
