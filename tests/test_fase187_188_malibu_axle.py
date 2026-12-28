import json
from pathlib import Path
from fangbridge.math_formal import axle_call
ROOT=Path(__file__).resolve().parents[1]
def test_malibu_axle_shadow_docs_catalog():
    cat={e["id"]:e for e in json.loads((ROOT/"config/tool-catalog.json").read_text())["entries"]}
    comp={c["id"]:c for c in json.loads((ROOT/"config/component-state.json").read_text())["components"]}
    assert cat["malibu-provider"]["state"]==comp["malibu-provider"]["state"]=="shadow"
    assert cat["malibu-provider"]["data_classes"]==["public"]
    assert "mai INTERNAL/SECRET/PII" in cat["malibu-provider"]["gate"]
    assert cat["axle-lean"]["doc"]=="docs/188-axle-eval-live-shadow.md"
    assert "all_providers_busy" in (ROOT/"docs/187-malibu-eval-live-shadow.md").read_text()
    assert "failed_declarations" in (ROOT/"docs/188-axle-eval-live-shadow.md").read_text()
    assert "AI21: SCARTATA" in (ROOT/"docs/REGISTRO-SCARTI.md").read_text()
def test_axle_sorry_failed_declarations_not_ok(tmp_path):
    secrets=tmp_path/"secrets.env"; secrets.write_text("AXLE_API_KEY=fake-test-only\n")
    def transport(url,payload,headers,timeout):
        return 200,{},json.dumps({"okay":True,"failed_declarations":["t"],"share_url":"https://example.invalid/x"})
    out=axle_call("check",{"content":"theorem t : False := sorry"},transport=transport,secrets_path=secrets)
    assert not out["ok"] and out["failed_declarations"]==["t"]
    assert "share_url" not in out["result"] and "fake-test-only" not in json.dumps(out)
