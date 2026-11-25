#!/bin/bash
# Quick offline test — forza il modello locale anche se online
echo "=== Testing LLM Gateway con provider=local ==="
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":{"prompt":"Dimmi ciao in italiano","provider":"local"}}}' | \
    LOCAL_MODEL_PATH="$HOME/.deepseek/models/qwen2.5-1.5b-instruct-q4_k_m.gguf" \
    python3 "$HOME/.deepseek/mcp-servers/llm_gateway.py" 2>/dev/null | \
    python3 -c "
import sys,json
r=json.load(sys.stdin)
data=json.loads(r['result']['content'][0]['text'])
print(f'Provider: {data.get(\"provider\",\"?\")}')
print(f'Online: {data.get(\"online\",False)}')
print(f'Text: {data.get(\"text\",\"ERROR\")[:200]}')
"
