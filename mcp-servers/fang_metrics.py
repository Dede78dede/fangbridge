"""Metriche JSONL leggere gateway/router: mai prompt o segreti."""
import json
import os
import time
from datetime import datetime, timezone

PATH = os.path.expanduser("~/.deepseek/logs/gateway-router-metrics.jsonl")
def record(server, tool, provider=None, model=None, latency_ms=None, ok=True, tokens=None, cost=None):
    try:
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        row={"ts":datetime.now(timezone.utc).isoformat(),"server":server,"tool":tool,"provider":provider,"model":model,"latency_ms":round(latency_ms,1) if latency_ms is not None else None,"ok":bool(ok),"tokens":tokens,"cost":cost}
        with open(PATH,"a") as f: f.write(json.dumps(row)+"\n")
        os.chmod(PATH,0o600)
    except Exception:
        pass
def timed(server, fn, req):
    start=time.time(); resp=None; ok=True
    try:
        resp=fn(req); return resp
    except Exception:
        ok=False; raise
    finally:
        if isinstance(req,dict) and req.get("method")=="tools/call":
            p=req.get("params",{}); a=p.get("arguments",{}) or {}
            if isinstance(resp,dict) and "error" in resp: ok=False
            record(server,p.get("name"),a.get("provider"),a.get("model"),(time.time()-start)*1000,ok)
