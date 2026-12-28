"""Test the new FangBridge Export MCP server."""
import sys, os, json, subprocess, time

sys.path.insert(0, '/path/to/fangbridge/src')
os.chdir('/path/to/fangbridge')

# Test 1: tools/list
req = '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
print("=== TEST 1: tools/list ===")
r = subprocess.run(["python3", "mcp-servers/fangbridge_export.py"], input=req, capture_output=True, text=True, timeout=5)
resp = json.loads(r.stdout.strip().split('\n')[-1])
tools = resp.get("result", {}).get("tools", [])
print(f"Tools: {[t['name'] for t in tools]}")
assert len(tools) == 2, f"Expected 2 tools, got {len(tools)}"

# Test 2: export_config
req2 = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"export_config","arguments":{}}}'
print("\n=== TEST 2: export_config ===")
r2 = subprocess.run(["python3", "mcp-servers/fangbridge_export.py"], input=req2, capture_output=True, text=True, timeout=5)
resp2 = json.loads(r2.stdout.strip().split('\n')[-1])
data = json.loads(resp2["result"]["content"][0]["text"])
assert "webui.port" in data, f"Missing webui.port in config export"
print(f"Config keys: {len(data)} — OK")

# Test 3: export_memory
req3 = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"export_memory","arguments":{}}}'
print("\n=== TEST 3: export_memory ===")
r3 = subprocess.run(["python3", "mcp-servers/fangbridge_export.py"], input=req3, capture_output=True, text=True, timeout=5)
resp3 = json.loads(r3.stdout.strip().split('\n')[-1])
data3 = json.loads(resp3["result"]["content"][0]["text"])
assert "tiers" in data3
assert "cache" in data3
print(f"Memory export: tiers={data3['tiers']}, cache={data3['cache']} — OK")

print("\n✅ Export MCP server: 3/3 tests pass")
