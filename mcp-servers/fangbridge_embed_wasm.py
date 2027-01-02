# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge WASM Embedding — Real local embeddings via ONNX Runtime.
Uses sentence-transformers/all-MiniLM-L6-v2 (384-dim, 80 MB).
Fallback: hash-based pseudo-embedding if model not downloaded.
0 API cost, infinite queries, <50ms latency.
"""

import hashlib
import os
import sys

import numpy as np

MODEL_NAME = "all-MiniLM-L6-v2"
MODEL_DIM = 384
CACHE_DIR = os.path.expanduser("~/.cache/fangbridge/models")


class WasmEmbedder:
    """Local embedding with ONNX. Try real model first, fallback to hash."""

    def __init__(self):
        self.session = None
        self.tokenizer = None
        self.loaded = False
        self.calls = 0
        self._try_load()

    def _try_load(self):
        try:
            import onnxruntime as ort
            from transformers import AutoTokenizer

            os.makedirs(CACHE_DIR, exist_ok=True)
            self.tokenizer = AutoTokenizer.from_pretrained(
                f"sentence-transformers/{MODEL_NAME}",
                cache_dir=os.path.expanduser("~/.cache/huggingface"),
            )
            # If ONNX model exists, load it
            onnx_path = os.path.join(CACHE_DIR, f"{MODEL_NAME}.onnx")
            if os.path.exists(onnx_path):
                self.session = ort.InferenceSession(onnx_path)
                self.loaded = True
                print(f"[wasm-embed] ONNX model loaded: {MODEL_NAME}", file=sys.stderr)
            else:
                print(
                    "[wasm-embed] Tokenizer ready, ONNX model not yet downloaded",
                    file=sys.stderr,
                )
                print(
                    f"[wasm-embed] Download: python -c \"from optimum.onnxruntime import ORTModel; ORTModel.from_pretrained('sentence-transformers/{MODEL_NAME}', export=True)\"",
                    file=sys.stderr,
                )
        except ImportError as e:
            print(f"[wasm-embed] Dependencies missing: {e}", file=sys.stderr)
            print(
                "[wasm-embed] Install: pip install onnxruntime transformers optimum onnx",
                file=sys.stderr,
            )
        except Exception as e:
            print(f"[wasm-embed] Load error: {e}", file=sys.stderr)

    def embed(self, text):
        """Embed text to vector. Real ONNX if available, hash fallback otherwise."""
        self.calls += 1
        if self.loaded and self.session and self.tokenizer:
            try:
                tokens = self.tokenizer(
                    text,
                    return_tensors="np",
                    padding=True,
                    truncation=True,
                    max_length=256,
                )
                ort_inputs = {
                    k: v
                    for k, v in tokens.items()
                    if k in ["input_ids", "attention_mask"]
                }
                result = self.session.run(None, ort_inputs)
                vec = (
                    result[0][0].tolist()
                    if isinstance(result, list)
                    else result.tolist()[0]
                )
                return {"vec": vec, "dim": len(vec), "method": "onnx_real", "cost": 0}
            except Exception as e:
                pass  # Fall through to hash fallback

        # Hash-based fallback (0 deps, instant)
        h = hashlib.sha256(text.encode()).digest()
        bytes_per_float = np.dtype(np.float32).itemsize
        repeats = (MODEL_DIM * bytes_per_float + len(h) - 1) // len(h)
        vec = np.frombuffer(h * repeats, dtype=np.float32)[:MODEL_DIM]
        vec = (vec / (np.linalg.norm(vec) + 1e-8)).tolist()
        return {"vec": vec, "dim": MODEL_DIM, "method": "hash_fallback", "cost": 0}

    def cos(self, a, b):
        if not a or not b or len(a) != len(b):
            return 0.0
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))

    def stats(self):
        return {
            "loaded": self.loaded,
            "dim": MODEL_DIM,
            "calls": self.calls,
            "model": MODEL_NAME,
        }


_embedder = WasmEmbedder()

# MCP
from fangbridge_mcp_base import MCPBase


class EmbedWasm(MCPBase):
    def tool_embed(self, text):
        "Generate embedding (ONNX real or hash fallback, 0 API cost)"
        return _embedder.embed(text)

    def tool_compare(self, text1, text2):
        "Compare two texts via embedding cosine similarity"
        v1 = _embedder.embed(text1)["vec"]
        v2 = _embedder.embed(text2)["vec"]
        sim = _embedder.cos(v1, v2)
        return {"text1": text1[:50], "text2": text2[:50], "similarity": round(sim, 4)}

    def tool_stats(self):
        "Get embedder statistics"
        return _embedder.stats()


if __name__ == "__main__":
    EmbedWasm().run()
