import json, os, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from fangbridge.gateway_contract import (QuotaBook, catalog_audit,
    duplicate_dict_keys, format_sse_event, openai_chat_response,
    parse_sse_data_line, provider_eligible, retryable_status, sse_delta_text)

class Contract(unittest.TestCase):
 def test_eligibility_free_first(self):
  self.assertEqual(provider_eligible("x",{"free":False,"key":"k"})[1],"paid_not_allowed")
  self.assertTrue(provider_eligible("x",{"free":False,"key":"k"},allow_paid=True)[0])
  self.assertEqual(provider_eligible("github-models",{"free":True,"key":"k","disabled":True})[1],"disabled")
  self.assertTrue(provider_eligible("pollinations",{"free":True,"key":""})[0])
  self.assertEqual(provider_eligible("groq",{"free":True,"key":""})[1],"missing_key")
 def test_quota_reserve_commit_release_once(self):
  committed={"daily":{},"monthly":{},"total":{}}
  book=QuotaBook(committed,{"a":(1,"daily")})
  tok=book.reserve("a"); self.assertIsNotNone(tok)
  self.assertIsNone(book.reserve("a"))  # reserved counts against quota
  self.assertTrue(book.release(tok)); self.assertFalse(book.commit(tok))
  tok=book.reserve("a"); self.assertTrue(book.commit(tok))
  self.assertFalse(book.commit(tok)); self.assertIsNone(book.reserve("a"))
  self.assertEqual(committed["daily"]["a"],1)
 def test_retry_and_sse_openai(self):
  self.assertTrue(retryable_status(429)); self.assertFalse(retryable_status(401))
  self.assertEqual(parse_sse_data_line("data:[DONE]"),"[DONE]")
  obj=parse_sse_data_line('data: {"choices":[{"delta":{"content":[{"text":"hi"}]}}]}')
  self.assertEqual(sse_delta_text(obj),"hi")
  self.assertTrue(format_sse_event("[DONE]").endswith("\n\n"))
  r=openai_chat_response("ok","m",prompt_tokens=2,completion_tokens=1)
  self.assertEqual(r["usage"]["total_tokens"],3)
 def test_catalog_audit_duplicates(self):
  self.assertEqual(duplicate_dict_keys('PROVIDERS={"a":{},"a":{}}'),["a"])
  audit=catalog_audit({"a":{"free":True,"key":"k"},"b":{"free":False,"key":"k"}},
                      [("a","a",10,"daily")])
  self.assertTrue(audit["ok"]); self.assertEqual(audit["paid"],["b"])
 def test_gateway_offline_reserve_retry_stream_catalog(self):
  # Subprocess with tmp HOME: no real usage/secrets, fake transport only.
  code=r'''
import json, os, sys, urllib.error
sys.path.insert(0, os.path.join(os.environ["FB_ROOT"],"mcp-servers"))
sys.path.insert(0, os.path.join(os.environ["FB_ROOT"],"src"))
os.environ["GROQ_API_KEY"]="synthetic-test-key"
import llm_gateway as gw
audit=gw.gateway_catalog_audit(); assert audit["ok"], audit
assert all(gw.PROVIDERS[k]["free"] for _n,k,_q,_p in gw.PRIORITY_ORDER)
assert "deepseek" not in [k for _n,k,_q,_p in gw.PRIORITY_ORDER]
# fake transport: 429 then success; payload must be identical object bytes
calls=[]
class Resp:
 def __init__(self,body): self._b=body
 def __enter__(self): return self
 def __exit__(self,*a): return False
 def read(self,n=-1): return self._b
class Req:
 def __init__(self,url,data=None,headers=None,method=None):
  self.url=url; self.data=data; self.headers=headers or {}
def urlopen(req,timeout=None):
 calls.append(req)
 if len(calls)==1:
  raise urllib.error.HTTPError(req.url,429,"rate", {"Retry-After":"0"}, None)
 return Resp(json.dumps({"choices":[{"message":{"content":"ok"}}],"model":"m"}).encode())
gw._urllib=lambda: (type("U",(),{"Request":Req,"urlopen":staticmethod(urlopen)}), urllib.error)
gw._record_breaker=lambda n,ok: None
gw.time.sleep=lambda s: None
r=gw.call_cloud("groq","hello"); assert r and r["text"]=="ok", r
assert len(calls)==2 and calls[0].data==calls[1].data
assert gw._usage_data["daily"].get("groq")==1  # committed once, not double
# stream handler exists and parses SSE
def urlopen_sse(req,timeout=None):
 return Resp(b'data: {"choices":[{"delta":{"content":"hi"}}]}\n\ndata: [DONE]\n')
# Resp.read(n) returns whole body once then must EOF: wrap
class SseResp(Resp):
 def __init__(self,b): super().__init__(b); self.done=False
 def read(self,n=-1):
  if self.done: return b""
  self.done=True; return self._b
gw._urllib=lambda: (type("U",(),{"Request":Req,"urlopen":staticmethod(lambda req,timeout=None: SseResp(b'data: {"choices":[{"delta":{"content":"hi"}}]}\n\ndata: [DONE]\n'))}), urllib.error)
chunks=list(gw.call_cloud_stream("groq","hello"))
assert any("hi" in c for c in chunks) and any("done" in c for c in chunks), chunks
resp=gw.handle({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_catalog_audit","arguments":{}}})
assert "result" in resp, resp
print("gateway-offline-ok")
'''
  import tempfile
  with tempfile.TemporaryDirectory() as td:
   env={**os.environ,"HOME":td,"FB_ROOT":str(ROOT)}
   proc=subprocess.run([sys.executable,"-c",code],capture_output=True,text=True,timeout=30,env=env)
   self.assertEqual(proc.returncode,0,proc.stderr[-2000:])
   self.assertIn("gateway-offline-ok",proc.stdout)
if __name__=="__main__": unittest.main()
