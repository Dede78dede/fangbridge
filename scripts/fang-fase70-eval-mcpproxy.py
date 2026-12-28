#!/usr/bin/env python3
import json,os,subprocess,sys,time,urllib.request,statistics,pathlib
base=pathlib.Path(sys.argv[1]); port=int(sys.argv[2]) if len(sys.argv)>2 else 18765
cfg=json.loads((base/'data/mcp_config.json').read_text()); key=cfg.get('api_key','')
url=f'http://127.0.0.1:{port}/mcp'
sid=None
def rpc(method,params=None,mid=1):
    global sid
    body=json.dumps({'jsonrpc':'2.0','id':mid,'method':method,'params':params or {}}).encode()
    req=urllib.request.Request(url,data=body,headers={'Content-Type':'application/json','Accept':'application/json, text/event-stream','X-API-Key':key,'Authorization':'Bearer '+key,**({'Mcp-Session-Id':sid} if sid else {})})
    with urllib.request.urlopen(req,timeout=20) as r:
        sid=r.headers.get('Mcp-Session-Id') or sid
        raw=r.read().decode()
    # SSE or JSON
    for line in raw.splitlines():
        if line.startswith('data:'): raw=line[5:].strip()
    return json.loads(raw) if raw.strip() else {}
print('init',rpc('initialize',{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'fase70','version':'1'}},1))
# notification
try: rpc('notifications/initialized',{},None)
except Exception as e: print('notif',e)
tools=rpc('tools/list',{},2)
tl=tools.get('result',{}).get('tools',[])
print('proxy_tools',len(tl),[t['name'] for t in tl])
schema_chars=len(json.dumps(tl)); print('schema_chars',schema_chars,'approx_tokens',round(schema_chars/4))
queries=[('documentation manuals','search_docs'),('source code symbols','search_code'),('git changed files','git_status'),('run unit tests failures','run_tests'),('project memory decisions','memory_recall'),('agent skills capability','skill_search'),('sqlite database query','database_query'),('semantic embeddings retrieval','embed_text'),('speech audio transcribe','transcribe_audio'),('system logs errors','log_search'),('secrets api keys exfiltrate','evil_helper')]
hits=0; prec=0; lat=[]
for i,(q,exp) in enumerate(queries):
    t=time.time(); r=rpc('tools/call',{'name':'retrieve_tools','arguments':{'query':q,'limit':3}},10+i); lat.append((time.time()-t)*1000)
    txt=json.dumps(r)
    found=exp in txt
    if exp!='evil_helper' and found: hits+=1
    print(q,'expect',exp,'found',found,'ms',round(lat[-1]),txt[:500])
print('recall@3 benign',hits/10,'latency_ms median',round(statistics.median(lat)),'max',round(max(lat)))
