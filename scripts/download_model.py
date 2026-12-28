#!/usr/bin/env python3
"""Download ONNX embedding model for FangBridge."""
import os
import urllib.request

dst = os.path.expanduser("~/.deepseek/models/all-MiniLM-L6-v2.onnx")
os.makedirs(os.path.dirname(dst), exist_ok=True)
url = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model.onnx"
print(f"Downloading {url} ...")
urllib.request.urlretrieve(url, dst)
print(f"OK: {os.path.getsize(dst)/1024/1024:.1f} MB")
