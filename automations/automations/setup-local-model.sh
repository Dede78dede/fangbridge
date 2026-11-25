#!/bin/bash
# FangBridge — download modello locale leggero per TUI offline
# Qwen2.5-1.5B-Instruct Q4_K_M (~1.0 GB) — ottimo per 3.3 GB RAM
set -e

MODEL_DIR="$HOME/.deepseek/models"
MODEL_FILE="qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_PATH="$MODEL_DIR/$MODEL_FILE"
HF_URL="https://huggingface.co/bartowski/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Qwen2.5-1.5B-Instruct-Q4_K_M.gguf"

mkdir -p "$MODEL_DIR"

echo "=== FangBridge Local Model Setup ==="
echo ""

# 1. Install llama.cpp
echo "[1/3] Installing llama.cpp..."
if ! command -v llama-cli &>/dev/null && ! command -v llama.cpp &>/dev/null; then
    sudo apt-get update -qq && sudo apt-get install -y llama.cpp
    echo "  llama.cpp installed"
else
    echo "  llama.cpp already installed"
fi

# 2. Download model
echo "[2/3] Downloading Qwen2.5-1.5B Q4_K_M (1.0 GB)..."
if [ -f "$MODEL_PATH" ]; then
    SIZE=$(du -h "$MODEL_PATH" | cut -f1)
    echo "  Model already downloaded: $SIZE"
else
    wget -q --show-progress -O "$MODEL_PATH" "$HF_URL" || \
    curl -L --progress-bar -o "$MODEL_PATH" "$HF_URL"
    echo "  Download complete"
fi

# 3. Test
echo "[3/3] Testing model..."
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_status","arguments":{}}}' | \
    python3 "$HOME/.deepseek/mcp-servers/llm_gateway.py" 2>/dev/null | \
    python3 -c "import sys,json; r=json.load(sys.stdin); d=json.loads(r['result']['content'][0]['text']); print(f'  Online: {d[\"online\"]}'); print(f'  Local model: {d[\"local_available\"]}')"

echo ""
echo "=== Setup completo ==="
echo "Modello: $MODEL_PATH"
echo "RAM usata: ~1.0 GB (compatibile con 3.3 GB sistema)"
echo "Usa: llm_gateway_call con provider='local' per forzare il modello locale"
