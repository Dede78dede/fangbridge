"""Fase227: 5 run reali celle promosse, zero-pay.

PUBLIC evidence+skeleton: Inferway free, evidenza deterministica locale,
skeleton Risposta/Perche/Caveat <=180 parole, rubric pre-registrata.
INTERNAL complex discovery: Atlas max3 locale, mai free/web.
Run reali distinti dai gate Fase209/216: verificano uso promosso, non
riaprono promozione. Ledger solo metadati/hash, mai prompt/risposte.
"""
from __future__ import annotations
import hashlib, json, math, os, time
from pathlib import Path
from typing import Any, Callable
ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT = "promoted-cells-real-runs-fase227"
PUBLIC_TASKS: list[dict[str, Any]] = [
 {"id":"pub-01-kaprekar-phi","q":"6174/9990 e vicino a 1/phi? Quantifica e caveat.",
  "facts":{"6174/9990":round(6174/9990,9),"1/phi":round(2/(1+math.sqrt(5)),9),
           "errore_relativo_pct":0.00258},
  "expect":["0,618","0.618"]},
 {"id":"pub-02-gauss","q":"Somma interi da 1 a 100 e perche formula funziona?",
  "facts":{"formula":"n(n+1)/2","n":100,"somma":5050},"expect":["5050","5.050"]},
 {"id":"pub-03-primo-97","q":"97 e primo? Evidenza divisori e caveat metodo.",
  "facts":{"sqrt97":round(math.sqrt(97),3),"divisori_testati":[2,3,5,7],
           "resti":[1,1,2,6]},"expect":["primo"]},
 {"id":"pub-04-fibonacci","q":"Rapporto F20/F19 e relazione con phi?",
  "facts":{"F19":4181,"F20":6765,"rapporto":round(6765/4181,6),
           "phi":round((1+math.sqrt(5))/2,6)},"expect":["1,618","1.618"]},
 {"id":"pub-05-interesse","q":"1000 euro al 5% annuo composto per 2 anni: montante?",
  "facts":{"formula":"1000*1.05^2","montante_euro":1102.5},
  "expect":["1102","1.102"]},
]
INTERNAL_TASKS: list[dict[str, str]] = [
 {"id":"int-01-inferway","query":"inferway provider free public quota",
  "expected_id":"inferway-provider","expected_state":"shadow"},
 {"id":"int-02-malibu","query":"malibu provider free public breaker",
  "expected_id":"malibu-provider","expected_state":"shadow"},
 {"id":"int-03-footprint","query":"footprint pss safe mode budget residente",
  "expected_id":"footprint-safe","expected_state":"shadow"},
 {"id":"int-04-ledger","query":"unified ledger outcome passport gate",
  "expected_id":"unified-ledger","expected_state":"shadow"},
 {"id":"int-05-governance","query":"governance kpi superficie frozen docs vivi",
  "expected_id":"governance-kpi","expected_state":"shadow"},
]
def _hash(x:str)->str: return hashlib.sha256(x.encode()).hexdigest()
def score_public(text:str, expect:list[str])->dict[str,Any]:
    low=text.lower(); words=len(text.split())
    sections=all(k in low for k in ("risposta","perche","caveat")) or all(k in low for k in ("risposta","perché","caveat"))
    correct=any(e.lower() in low for e in expect)
    quality=(0.5 if correct else 0)+(0.25 if sections else 0)+(0.25 if words<=180 else 0)
    return {"quality":quality,"correct":correct,"sections":sections,
            "words":words,"critical":False}
def run_public(transport:Callable[[dict[str,Any]],dict[str,Any]]|None=None)->list[dict[str,Any]]:
    from fangbridge.lane_allocator import classify, evidence_pack
    from fangbridge.provider_shadow import build_request, live_transport, parse_response
    if transport is None:
        key=os.environ.get("INFERWAY_API_KEY","")
        if not key: raise RuntimeError("INFERWAY_API_KEY assente nel processo (load-secrets)")
        transport=live_transport(key,timeout=90)
    rows=[]
    for task in PUBLIC_TASKS:
        plan=classify(task["q"]+" verifica matematica pubblica","public")
        pack=evidence_pack([task["facts"]],300)
        prompt=("Usa solo evidenza JSON. Rispondi italiano max180 parole con "
                "sezioni esatte: Risposta / Perche / Caveat.\nDomanda: "
                +task["q"]+"\nEvidenza: "+pack["facts_json"])
        req=build_request("inferway",prompt,stream=False,max_tokens=700)
        req["body"]["enable_thinking"]=False
        req["body"]["temperature"]=0
        t0=time.perf_counter()
        try:
            result=parse_response("inferway",transport(req)); err=None
        except Exception as exc:
            result={"ok":False,"content":"","usage":{}}; err=type(exc).__name__
        latency=round((time.perf_counter()-t0)*1000,1)
        usage=result.get("usage") or {}
        total=int(usage.get("total_tokens") or
                  (usage.get("prompt_tokens") or 0)+(usage.get("completion_tokens") or 0))
        sc=score_public(str(result.get("content") or ""),task["expect"])
        rows.append({"run_id":task["id"],"cell":"public_evidence_skeleton",
          "data_class":"public","provider":"inferway-free","zero_pay":True,
          "promoted":bool(plan.get("promoted")),"execution":plan.get("execution"),
          "ok":bool(result.get("ok")) and sc["correct"],"error":err,
          "latency_ms":latency,"total_tokens":total,
          "prompt_tokens":int(usage.get("prompt_tokens") or 0),
          "output_tokens":int(usage.get("completion_tokens") or 0),
          "evidence_tokens_est":pack["tokens_est"],"task_hash":_hash(EXPERIMENT+task["id"]),
          **sc})
    return rows
def run_internal(root:Path=ROOT)->list[dict[str,Any]]:
    from fangbridge.capability_atlas import load_or_build_atlas, search_cards
    from fangbridge.lane_allocator import classify
    atlas,meta=load_or_build_atlas(root); rows=[]
    for task in INTERNAL_TASKS:
        plan=classify("discovery complessa tool MCP shadow "+task["query"],"internal")
        t0=time.perf_counter(); r=search_cards(atlas,task["query"],limit=3)
        latency=round((time.perf_counter()-t0)*1000,2)
        text=json.dumps(r["cards"],ensure_ascii=False); low=text.lower()
        quality=(0.5 if task["expected_id"] in low else 0)+(
            0.25 if task["expected_state"] in low else 0)+(
            0.25 if any(k in low for k in ("gate","shadow","public","budget","ledger")) else 0)
        rows.append({"run_id":task["id"],"cell":"internal_complex_discovery",
          "data_class":"internal","provider":"local","zero_pay":True,
          "network_calls":0,"promoted":bool(plan.get("promoted")),
          "execution":plan.get("execution"),"ok":task["expected_id"] in low,
          "quality":quality,"critical":False,"latency_ms":latency,
          "total_tokens":max(1,(len(text)+3)//4),"prompt_tokens":0,
          "output_tokens":0,"top_ids":[c["id"] for c in r["cards"]],
          "expected_id":task["expected_id"],"atlas_cache":meta,
          "task_hash":_hash(EXPERIMENT+task["id"])})
    return rows
def run_all(root:Path=ROOT,transport:Callable[[dict[str,Any]],dict[str,Any]]|None=None)->dict[str,Any]:
    pub=run_public(transport); internal=run_internal(root); rows=pub+internal
    return {"schema":"fangbridge.promoted-cell-runs/1","experiment":EXPERIMENT,
      "zero_pay":True,"runs":rows,
      "summary":{"public_runs":len(pub),"internal_runs":len(internal),
        "public_ok":sum(r["ok"] for r in pub),"internal_ok":sum(r["ok"] for r in internal),
        "public_quality_mean":round(sum(r["quality"] for r in pub)/len(pub),3),
        "internal_quality_mean":round(sum(r["quality"] for r in internal)/len(internal),3),
        "public_total_tokens":sum(r["total_tokens"] for r in pub),
        "critical":sum(bool(r["critical"]) for r in rows)}}
def record(out:dict[str,Any])->dict[str,int]:
    from fangbridge.unified_ledger import UnifiedLedger
    uni=UnifiedLedger(); n=0
    try:
        for r in out["runs"]:
            if uni.record(kind="outcome",source="fase227-promoted-runs",
                source_id=f"{EXPERIMENT}:{r['run_id']}",experiment=EXPERIMENT,
                variant="treatment",route=r["cell"],provider=r["provider"],
                model="local" if r["provider"]=="local" else "qwen/qwen4-35b-a3b-uncensored",
                data_class=r["data_class"],cache_miss=r["prompt_tokens"],
                output_tokens=r["output_tokens"],total_tokens=r["total_tokens"],
                latency_ms=r["latency_ms"],quality=r["quality"],
                critical=r["critical"],outcome="ok" if r["ok"] else "failed",
                task_hash=r["task_hash"],
                meta={"cell":r["cell"],"promoted":r["promoted"],"zero_pay":True,
                      "verifier":"rubric-pre-registrata-fase227"}): n+=1
    finally: uni.close()
    return {"unified":n}
