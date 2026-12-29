"""Fase230: AirLLM e Sarashina scartate, registro/doc/coesione, no wiring."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_registro_e_doc230():
    reg = (ROOT / "docs/REGISTRO-SCARTI.md").read_text(encoding="utf-8")
    doc = (ROOT / "docs/230-registro-scarti-airllm-sarashina.md").read_text(
        encoding="utf-8")
    coe = (ROOT / "docs/COESIONE.md").read_text(encoding="utf-8")
    for text in (reg, doc, coe):
        assert "AirLLM" in text and "Sarashina" in text
    assert "SCARTATA" in reg and "Fase230" in reg
    assert "GPU" in doc and "Giappone" in doc and "training" in doc


def test_nessun_wiring_provider():
    for base in ("config", "src"):
        for path in (ROOT / base).rglob("*"):
            if path.name == "api-matrix.json":
                continue  # registro scarti Fase262, non wiring
            if path.is_file() and path.suffix in {".toml", ".json", ".py"}:
                text = path.read_text(encoding="utf-8", errors="ignore").lower()
                assert "airllm" not in text, path
                assert "sarashina" not in text, path
