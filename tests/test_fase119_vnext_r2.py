from pathlib import Path
import asyncio, importlib.util, json, os, sys, tempfile, time, unittest
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0,os.path.join(ROOT,"mcp-servers")); sys.path.insert(0,os.path.join(ROOT,"src"))
from fangbridge_proc import run_bounded
from fangbridge.protocols.mcp_adapter import MCPAdapter

def load(name,path):
 spec=importlib.util.spec_from_file_location(name,os.path.join(ROOT,path)); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

class R2(unittest.TestCase):
 def test_output_cap_streaming_and_reap(self):
  r=run_bounded([sys.executable,"-c","import sys;sys.stdout.write('x'*1000000)"],timeout=5,output_cap=4096)
  self.assertTrue(r["output_limited"]); self.assertEqual(len(r["stdout"]),4096); self.assertTrue(r["stdout_truncated"])
 def test_timeout_term_ignore_reaped(self):
  t=time.monotonic(); r=run_bounded([sys.executable,"-c","import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(60)"],timeout=.2,grace=.2)
  self.assertTrue(r["timed_out"]); self.assertLess(time.monotonic()-t,3)
 def test_health_strict_lifecycle_and_core_order(self):
  h=load("health_r2","hooks/health_refresh_hook.py")
  self.assertEqual(h.CORE_SERVERS,("codebase-memory","Engram","fangbridge-contract"))
  code="import sys,json\nfor l in sys.stdin:\n r=json.loads(l)\n if r.get('method')=='initialize': print(json.dumps({'jsonrpc':'2.0','id':1,'result':{'protocolVersion':'2024-11-05','serverInfo':{'name':'x'}}}),flush=True)\n elif r.get('method')=='tools/list': print(json.dumps({'jsonrpc':'2.0','id':2,'result':{'tools':[]}}),flush=True)"
  ok,_,cls=h.probe(sys.executable,["-c",code],timeout=3); self.assertTrue(ok,cls)
 def test_adapter_lifecycle(self):
  async def greet(name): return {"hello":name}
  a=MCPAdapter("x",{"greet":greet})
  init=asyncio.run(a.handle({"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}))
  self.assertIn("serverInfo",init["result"])
  self.assertIsNone(asyncio.run(a.handle({"jsonrpc":"2.0","method":"notifications/initialized"})))
  tools=asyncio.run(a.handle({"jsonrpc":"2.0","id":2,"method":"tools/list"}))["result"]["tools"]
  self.assertEqual(tools[0]["inputSchema"]["required"],["name"])
  bad=asyncio.run(a.handle({"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"no","arguments":{}}}))
  self.assertEqual(bad["error"]["code"],-32602)
 def test_registry_binary_invocation_deterministic_atomic(self):
  rb=load("rebuild_r2","mcp-servers/rebuild_registry.py")
  with tempfile.TemporaryDirectory() as d:
   fake=os.path.join(d,"fake-mcp"); Path(fake).write_text("#!/usr/bin/env python3\nimport sys,json\nfor l in sys.stdin:\n r=json.loads(l)\n if r.get('method')=='initialize': print(json.dumps({'jsonrpc':'2.0','id':1,'result':{'protocolVersion':'x','serverInfo':{}}}),flush=True)\n elif r.get('method')=='tools/list': print(json.dumps({'jsonrpc':'2.0','id':2,'result':{'tools':[{'name':'b'},{'name':'a'}]}}),flush=True)\n"); os.chmod(fake,0o755)
   cfg=os.path.join(d,"mcp.json"); Path(cfg).write_text(json.dumps({"servers":{"bin":{"command":fake,"args":[]}}}))
   reg=rb.build(cfg,workers=1); self.assertEqual(list(reg["bin"]["tools"]),["a","b"])
   self.assertEqual(rb.canonical_hash(reg),rb.canonical_hash(json.loads(json.dumps(reg))))
   out=os.path.join(d,"reg.json"); rb.write_atomic(out,reg); self.assertEqual(json.loads(Path(out).read_text()),reg)
if __name__=="__main__": unittest.main()
