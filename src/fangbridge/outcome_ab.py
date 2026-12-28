"""Fase92 outcome reali privacy-safe + A/B shadow deterministico.

Ledger locale 600: solo hash task, route/provider/modello, token, latenza,
qualita/verifier, outcome. Mai prompt/risposta/segreti. Promozione shadow
solo con campioni reali sufficienti, zero critici e gate operator esplicito.
"""
from __future__ import annotations
import hashlib, json, os, sqlite3, statistics, time
from pathlib import Path
from typing import Any
DEFAULT=Path.home()/".local/state/fangbridge/outcome-ab.sqlite3"
ROUTES={"deterministic","free_public","flash","pro","pro_critical","blocked_gate","dsh_shadow","atlas_cli","metarouter_mcp"}  # Fase177
def task_hash(text:str)->str: return hashlib.sha256(text.encode()).hexdigest()
def ab_variant(experiment:str,task_id:str,split:float=0.5)->str:
    if not 0<split<1: raise ValueError("split")
    h=int(hashlib.sha256(f"{experiment}:{task_id}".encode()).hexdigest()[:8],16)/0xffffffff
    return "treatment" if h<split else "control"
class OutcomeLedger:
    def __init__(self,path:Path|str=DEFAULT):
        self.path=Path(path).expanduser(); self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.db=sqlite3.connect(self.path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS outcomes(
          id INTEGER PRIMARY KEY,ts REAL,task_hash TEXT,experiment TEXT,variant TEXT,
          route TEXT,provider TEXT,model TEXT,data_class TEXT,cache_miss INTEGER,
          output_tokens INTEGER,latency_ms REAL,quality REAL,verifier TEXT,
          outcome TEXT,critical INTEGER,source TEXT)""")
        self.db.commit()
        try: os.chmod(self.path,0o600)
        except OSError: pass
    def close(self) -> None: self.db.close()
    def record(self,*,task:str,route:str,outcome:str,experiment:str="cascade",
               variant:str|None=None,provider:str="",model:str="",data_class:str="internal",
               cache_miss:int=0,output_tokens:int=0,latency_ms:float=0,quality:float|None=None,
               verifier:str="",critical:bool=False,source:str="manual")->int:
        if route not in ROUTES: raise ValueError(route)
        if data_class!="public" and route in ("free_public","dsh_shadow"): raise ValueError("free/dsh_shadow solo public")
        variant=variant or ab_variant(experiment,task)
        cur=self.db.execute("""INSERT INTO outcomes(ts,task_hash,experiment,variant,route,
          provider,model,data_class,cache_miss,output_tokens,latency_ms,quality,
          verifier,outcome,critical,source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (time.time(),task_hash(task),experiment,variant,route,provider,model,data_class,
           int(cache_miss),int(output_tokens),float(latency_ms),quality,verifier,
           outcome,int(critical),source))
        self.db.commit(); return int(cur.lastrowid or 0)
    def import_budget(self,path:Path|str|None=None)->int:
        p=Path(path).expanduser() if path else Path.home()/".local/state/fangbridge/codewhale-budget-ledger.sqlite3"
        if not p.is_file(): return 0
        src=sqlite3.connect(f"file:{p}?mode=ro",uri=True); n=0
        try:
            rows=src.execute("""SELECT phase,session,task_class,data_class,provider,model,
              cache_miss,output_tokens,outcome FROM budget_usage""").fetchall()
            existing={r[0] for r in self.db.execute("SELECT task_hash FROM outcomes WHERE source='budget-ledger'")}
            for phase,session,task_class,dc,provider,model,miss,out,outcome in rows:
                key=f"budget:{phase}:{session}:{task_class}:{outcome}:{miss}:{out}"
                if task_hash(key) in existing: continue
                route="free_public" if dc=="public" and "free" in str(provider) else ("flash" if "flash" in str(model) else "pro")
                self.record(task=key,route=route,outcome=str(outcome or "unknown"),
                  experiment="codewhale-real-runs",provider=str(provider or ""),model=str(model or ""),
                  data_class=str(dc or "internal"),cache_miss=int(miss or 0),
                  output_tokens=int(out or 0),verifier="budget-ledger",source="budget-ledger"); n+=1
        finally: src.close()
        return n
    def report(self,experiment:str|None=None)->dict[str,Any]:
        q="SELECT variant,route,outcome,cache_miss,output_tokens,latency_ms,quality,critical FROM outcomes"
        args=[]
        if experiment: q+=" WHERE experiment=?"; args=[experiment]
        rows=self.db.execute(q,args).fetchall()
        def agg(sel: list[Any]) -> dict[str, Any]:
            miss=[r[3] for r in sel]; qual=[r[6] for r in sel if r[6] is not None]
            lat=[r[5] for r in sel if r[5]]
            return {"n":len(sel),"success":sum(r[2] in ("ok","success","pass","turn_end") for r in sel),
              "critical":sum(r[7] for r in sel),"cache_miss_total":sum(miss),
              "cache_miss_mean":round(statistics.mean(miss),1) if miss else None,
              "quality_mean":round(statistics.mean(qual),3) if qual else None,
              "latency_p50_ms":round(statistics.median(lat),1) if lat else None}
        variants={v:agg([r for r in rows if r[0]==v]) for v in ("control","treatment")}
        routes={r:agg([x for x in rows if x[1]==r]) for r in sorted({x[1] for x in rows})}
        enough=all(variants[v]["n"]>=25 for v in variants)
        crit=sum(r[7] for r in rows)
        return {"schema":"fangbridge.outcome-ab/1","experiment":experiment,"total":len(rows),
          "variants":variants,"routes":routes,"critical":crit,
          "promotion":{"eligible":False,"reason":"gate operator sempre richiesto",
            "samples_enough_25_each":enough,"zero_critical":crit==0,
            "note":"outcome reali etichettati; nessun outcome inventato"}}
