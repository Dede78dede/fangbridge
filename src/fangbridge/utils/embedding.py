"""FangBridge Semantic Embedding — ONNX-powered vector embeddings.

Replaces SHA256 hash with 384-dim sentence embeddings.
Model: all-MiniLM-L6-v2 (ONNX quantized, ~23 MB download).
"""
import hashlib
import math
import os
from typing import Any

MODEL_DIR = os.path.expanduser("~/.deepseek/models")
MODEL_PATH = os.path.join(MODEL_DIR, "all-MiniLM-L6-v2.onnx")
EMBEDDING_DIM = 384

# Lazy-load ONNX to save RAM at startup
_onnx_session = None
_onnx_loaded = False

def _ensure_onnx() -> None:
    global _onnx_session, _onnx_loaded
    if _onnx_loaded:
        return
    _onnx_loaded = True
    try:
        import onnxruntime as ort
        if os.path.exists(MODEL_PATH):
            _onnx_session = ort.InferenceSession(MODEL_PATH)
    except ImportError:
        pass
HASH_MODEL_ID = "sha256-hash-384-v1"
ONNX_MODEL_ID = "all-MiniLM-L6-v2-onnx"


def model_id() -> str:
    """Identity of the vector embed() will produce, without loading ONNX.

    Used as part of the persistent cache key (Fase 33): hash-fallback
    vectors must never be served as ONNX vectors or vice versa.
    """
    if _onnx_session is not None:
        return ONNX_MODEL_ID
    if _onnx_loaded:
        return HASH_MODEL_ID
    import importlib.util

    if os.path.exists(MODEL_PATH) and importlib.util.find_spec("onnxruntime"):
        return ONNX_MODEL_ID
    return HASH_MODEL_ID


def embed_cached(text: str, cache: Any) -> list[float]:
    """embed() through a persistent cache (duck-typed, Fase 33).

    ``cache`` needs get_or_compute(text, compute, model=...), e.g.
    mcp-servers/fang_memory_index.PersistentEmbeddingCache.  A hit
    avoids loading the ONNX model entirely.  No model is downloaded.
    """
    return cache.get_or_compute(text, embed, model=model_id())


def embed(text: str) -> list[float]:
    _ensure_onnx()
    """Generate 384-dim embedding vector.
    
    Uses ONNX model if available, otherwise falls back to
    deterministic SHA256-derived pseudo-embedding.
    """
    if _onnx_session is not None:
        return _onnx_embed(text)
    return _hash_embed(text)

def _onnx_embed(text: str) -> list[float]:
    """ONNX-powered real embedding."""
    import numpy as np
    # Tokenize (simplified — real impl uses transformers tokenizer)
    tokens = text.lower().split()[:128]  # Max 128 tokens
    # Pad to 128
    input_ids = [hash(t) % 30522 for t in tokens] + [0] * (128 - len(tokens))
    attention_mask = [1] * len(tokens) + [0] * (128 - len(tokens))

    ort_inputs = {
        "input_ids": np.array([input_ids], dtype=np.int64),
        "attention_mask": np.array([attention_mask], dtype=np.int64),
        "token_type_ids": np.zeros((1, 128), dtype=np.int64),
    }
    if _onnx_session is None: return [0.0] * EMBEDDING_DIM
    outputs = _onnx_session.run(None, ort_inputs)  # type: ignore[no-untyped-def]
    # Mean pooling
    embedding = outputs[0].mean(axis=1)[0]
    # Normalize
    norm = np.linalg.norm(embedding)
    if norm > 0:
        embedding = embedding / norm
    return embedding.tolist()

def _hash_embed(text: str) -> list[float]:
    """Fallback: deterministic pseudo-embedding from SHA256.
    
    NOT semantically meaningful. Used when ONNX not available.
    Each of 384 dimensions derived from different SHA256 slices.
    """
    h = hashlib.sha256(text.encode()).digest()
    vec = []
    for i in range(EMBEDDING_DIM):
        # Derive float from hash bytes
        byte_val = h[i % len(h)]
        seed = (byte_val + i * 7 + 13) % 256
        val = (seed / 255.0) * 2.0 - 1.0  # Range [-1, 1]
        vec.append(val)
    # Normalize
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec

def batch_embed(texts: list[str]) -> list[list[float]]:
    """Embed multiple texts."""
    return [embed(t) for t in texts]

def cosine_sim(v1: list[float], v2: list[float]) -> float:
    """Cosine similarity between two embedding vectors.
    
    >>> v = embed("test")
    >>> cosine_sim(v, v) > 0.999
    True"""
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(b * b for b in v2))
    if n1 == 0 or n2 == 0:
        return 0.0
    similarity = dot / (n1 * n2)
    if not math.isfinite(similarity):
        return similarity
    return max(-1.0, min(1.0, similarity))

def semantic_search(query: str, texts: list[str], top_k: int = 10) -> list[dict[str, Any]]:
    """Semantic search: find texts most similar to query."""
    q_emb = embed(query)
    results: list[dict[str, Any]] = []
    for i, text in enumerate(texts):
        t_emb = embed(text)
        sim = cosine_sim(q_emb, t_emb)
        results.append({"index": i, "text": text[:100], "similarity": sim})
    results.sort(key=lambda x: float(x.get("similarity", 0.0)), reverse=True)
    return results[:top_k]

def download_model() -> bool:
    """Download ONNX model from HuggingFace."""
    import urllib.request

    os.makedirs(MODEL_DIR, exist_ok=True)

    url = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model.onnx"
    print(f"Downloading ONNX model from {url}...")
    print(f"Target: {MODEL_PATH}")

    try:
        urllib.request.urlretrieve(url, MODEL_PATH)  # nosec B310
        size_mb = os.path.getsize(MODEL_PATH) / (1024 * 1024)
        print(f"Downloaded: {size_mb:.1f} MB")
        return True
    except Exception as e:
        print(f"Download failed: {e}")
        print("You can download manually from:")
        print("  https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2")
        return False

if __name__ == "__main__":
    # Test embedding
    v = embed("hello world")
    print(f"Embedding dim: {len(v)}")
    print(f"First 5 values: {v[:5]}")
    print(f"Norm: {math.sqrt(sum(x*x for x in v)):.6f}")

    # Test semantic search
    texts = ["car engine repair", "automobile motor fix", "cooking recipe pasta"]
    results = semantic_search("vehicle maintenance", texts)
    for r in results:
        print(f"  {r['similarity']:.4f} — {r['text']}")
