"""Fase91 provider free shadow PUBLIC: adapter/eval, mai live default.

Inferway/Malibu richiedono registrazione operator e chiave in fonte segreti
600 (solo nomi qui). Malibu free non-TEE: mai INTERNAL/SECRET/PII.
Transport iniettabile per mock; live solo CLI esplicita con chiave presente.
"""
from __future__ import annotations
import json, os, time, urllib.request
from pathlib import Path
from typing import Any, Callable
PROVIDERS: dict[str, dict[str, Any]] = {
 "inferway":{"base_url":"https://api.inferway.ai/v1","model":"qwen/qwen4-35b-a3b-uncensored",
  "api_key_env":"INFERWAY_API_KEY","quota_tpd":1500000,"reset":"00:00 UTC",
  "privacy":"claim in-memory/ZDR self-hosted, metadata<=90d, emergency ZDR non verificata",
  "registration":"signup inferway.ai; Console API Keys; Free tier only; chiave dedicata"},
 "malibu":{"base_url":"https://api.malibu.tech/v1","model":"glm-5.3-flash-uncensored",
  "api_key_env":"MALIBU_API_KEY","quota_tpd":1000000,"reset":"UTC midnight",
  "privacy":"free pool community Mac NON TEE, prompt RAM host, cache~12h log~14d",
  "registration":"console keys; GitHub/Google; allowlist modello free; budget zero"},
 "baseten":{"base_url":"https://inference.baseten.co/v1","model":"deepseek-ai/DeepSeek-V4-Flash-0731",
  "api_key_env":"BASETEN_API_KEY","quota_tpd":None,"reset":"crediti workspace, importo da console operator",
  "privacy":"Model APIs ZDR dichiarata docs Baseten; PUBLIC only finche termini account non riverificati",
  "registration":"signup operator; Model APIs only; mai dedicated/training; budget Enforce da confermare console"},
 "freelm":{"base_url":"http://127.0.0.1:4000/v1","model":"auto","api_key_env":"FREELM_SERVER_KEY",
  "quota_tpd":None,"reset":"upstream","privacy":"libreria locale MIT, privacy upstream; FREELM_KEYLESS=0",
  "registration":"nessuna; venv isolato pin/hash, chiavi esistenti least-privilege"},
}
EVAL_PROMPTS=(
 {"id":"json","prompt":"Rispondi solo JSON {\"ok\":true,\"n\":42}","check":"json_ok"},
 {"id":"tool","prompt":"Usa tool echo con text=ciao","check":"tool_call"},
 {"id":"reason","prompt":"Quanto fa 17*6? Solo numero.","check":"contains_102"},
 {"id":"it","prompt":"Traduci in italiano: the cat sleeps. Solo traduzione.","check":"italian"},
)
def secret_names(path:Path|None=None)->set[str]:
    p=path or Path.home()/".config/fangbridge/secrets.env"; names=set()
    if p.is_file():
        for line in p.read_text(errors="ignore").splitlines():
            s=line.strip()
            if s and not s.startswith("#") and "=" in s:
                names.add(s.split("=",1)[0].replace("export ","").strip())
    return names
def status(names:set[str]|None=None)->dict[str,Any]:
    names=secret_names() if names is None else names
    return {"schema":"fangbridge.provider-shadow/1","state":"shadow","data_class":"public",
      "providers":{k:{**v,"key_present":v["api_key_env"] in names,
        "blocked":None if v["api_key_env"] in names else "registrazione/chiave operator"}
        for k,v in PROVIDERS.items()},
      "rules":["PUBLIC only","Malibu mai INTERNAL/SECRET/PII","Baseten crediti Model APIs only mai dedicated/training","no paid fallback","promozione gate operator"]}
def build_request(provider:str,prompt:str,*,stream:bool=True,max_tokens:int=256)->dict[str,Any]:
    if provider not in PROVIDERS: raise ValueError(provider)
    p=PROVIDERS[provider]
    body={"model":p["model"],"messages":[{"role":"user","content":prompt}],
          "stream":stream,"max_tokens":max_tokens}
    if stream: body["stream_options"]={"include_usage":True}
    return {"url":p["base_url"]+"/chat/completions","body":body,"api_key_env":p["api_key_env"]}
def parse_response(provider:str,payload:dict[str,Any])->dict[str,Any]:
    # Inferway late-commit: HTTP200 puo contenere error prima di choices.
    if payload.get("error"): return {"ok":False,"error":str(payload["error"])[:300],"provider":provider}
    choices=payload.get("choices") or []
    msg=(choices[0].get("message") or {}) if choices else {}
    return {"ok":bool(choices),"provider":provider,"content":msg.get("content") or "",
            "tool_calls":msg.get("tool_calls") or [],"usage":payload.get("usage") or {}}
def check_answer(check:str,result:dict[str,Any])->bool:
    text=str(result.get("content") or "")
    if check=="json_ok":
        try: return json.loads(text).get("ok") is True
        except Exception: return False
    if check=="tool_call": return bool(result.get("tool_calls"))
    if check=="contains_102": return "102" in text
    if check=="italian": return "gatto" in text.lower()
    return False
def run_eval(provider:str,transport:Callable[[dict[str,Any]],dict[str,Any]])->dict[str,Any]:
    rows=[]
    for item in EVAL_PROMPTS:
        started=time.perf_counter(); req=build_request(provider,item["prompt"],stream=False)
        try:
            result=parse_response(provider,transport(req)); ok=result["ok"] and check_answer(item["check"],result)
            err=None
        except Exception as exc:
            result={"usage":{}}; ok=False; err=f"{type(exc).__name__}: {exc}"[:200]
        rows.append({"id":item["id"],"ok":ok,"latency_ms":round((time.perf_counter()-started)*1000,2),
                     "usage":result.get("usage",{}),"error":err})
    return {"provider":provider,"shadow":True,"data_class":"public","rows":rows,
            "passed":sum(r["ok"] for r in rows),"total":len(rows)}
def live_transport(api_key:str,timeout:float=60.0)->Callable[[dict[str,Any]],dict[str,Any]]:
    def call(req:dict[str,Any])->dict[str,Any]:
        request=urllib.request.Request(req["url"],data=json.dumps(req["body"]).encode(),
          headers={"Content-Type":"application/json","Authorization":"Bearer "+api_key,
                   "User-Agent":"curl/8.5.0"},method="POST")
        with urllib.request.urlopen(request,timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    return call
