import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def test_inferway_shadow_doc_catalog_component():
    cat={e["id"]:e for e in json.loads((ROOT/"config/tool-catalog.json").read_text())["entries"]}
    comp={c["id"]:c for c in json.loads((ROOT/"config/component-state.json").read_text())["components"]}
    assert cat["inferway-provider"]["state"]=="shadow"
    assert comp["inferway-provider"]["state"]=="shadow"
    assert cat["inferway-provider"]["data_classes"]==["public"]
    doc=(ROOT/"docs/186-inferway-eval-live-shadow.md").read_text()
    for needle in ("1.500.000","20.000.000","2027-01-25","3/4","Streaming","Tool calling","PUBLIC only","secrets.env"):
        assert needle in doc
    assert "Fase186 Inferway" in (ROOT/"docs/COESIONE.md").read_text()
