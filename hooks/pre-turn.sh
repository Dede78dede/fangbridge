#!/bin/bash
# FangBridge Pre-Turn Hook — Auto-load Engram context + Smart Warm + Skill Detector.
# Runs in background (< 2s) before every DeepSeek TUI turn.
# ═══ FIRE MARKER — per verificare che CodeWhale esegua il hook ═══
date '+%Y-%m-%d %H:%M:%S' >> "$HOME/.deepseek/logs/hooks/hook_fire.log" 2>/dev/null || true

set -e
BASE="$HOME/.deepseek"
PYTHON="python3"
LOG="$BASE/logs/hooks/pre-turn.log"
mkdir -p "$(dirname "$LOG")"

# ═══ 0.0. AUTO-START FANGBRIDGE ═══
bash "$BASE/automations/fangbridge_auto_start.sh" 2>>"$LOG" &

# ═══ 0.03. MCP LOGGER — health check e log di tutte le chiamate MCP ═══
$PYTHON "$BASE/mcp-servers/fangbridge_mcp_logger.py" --health 2>>"$LOG" &

# ═══ 0.04. PHONE CHAT — auto-launch ngrok tunnel for mobile access ═══
bash "$BASE/automations/phone_chat_launcher.sh" 2>>"$LOG" &

# ═══ 0.05. CAPABILITIES CHECK — what's available? 0€, <5s ═══
$PYTHON "$BASE/mcp-servers/fangbridge_capabilities.py" 2>>"$LOG" &

# ═══ 0.1. BACKGROUND SERVICES — launch once at TUI startup ═══
if [ ! -f "$BASE/data/.bg_services_started" ]; then
    $PYTHON "$BASE/mcp-servers/fangbridge_background_launcher.py" 2>>"$LOG" &
    touch "$BASE/data/.bg_services_started"
fi

LAST_MSG="${FB_LAST_MESSAGE:-}"

# ═══ 0. ENGRAM PRE-FETCH — active context injection ═══
if [ -x /home/linuxbrew/.linuxbrew/bin/engram ]; then
    $PYTHON -c "
import subprocess, json, os
try:
    r = subprocess.run(['/home/linuxbrew/.linuxbrew/bin/engram', 'search', '--limit', '5', '--format', 'json', '--query', '*'],
                       capture_output=True, text=True, timeout=8)
    if r.returncode == 0 and r.stdout.strip():
        results = json.loads(r.stdout) if r.stdout.strip() else []
        print(f'[pre-turn] Engram: {len(results)} recent entries pre-fetched')
        with open(os.path.expanduser('~/.deepseek/data/engram_context.json'), 'w') as f:
            json.dump(results[:5], f)
except: pass
" 2>/dev/null &
fi

# ═══ 0. SKILL TRACKER — mostra stato skill attive dal turno precedente ═══
$PYTHON -c "
import json,subprocess,os
req=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'skill_tracker_status','arguments':{}}})
try:
    r=subprocess.run(['python3',os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_skill_tracker.py')],
        input=req+'\\n',capture_output=True,text=True,timeout=5)
    for line in r.stdout.strip().split('\\n'):
        try:
            resp=json.loads(line)
            if 'result' in resp:
                d=json.loads(resp['result']['content'][0]['text'])
                active=d.get('active_skills',[])
                stats=d.get('stats',{})
                if active:
                    print(f'[pre-turn] Skill attive: {active}')
                print(f'[pre-turn] Tracker stats: {stats.get(\"total_loads\",0)} load, {stats.get(\"total_unloads\",0)} unload, ~{stats.get(\"tokens_saved\",0)} token risparmiati')
        except: pass
except: pass
" 2>/dev/null &

# ═══ 1. Auto-load Engram context for session continuity (0 token) ═══
$PYTHON -c "
import json,subprocess,os
req = json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'mem_context','arguments':{}}})
try:
    r = subprocess.run(['python3', os.path.expanduser('~/.deepseek/mcp-servers/mem_context.py')],
        input=req+'\n', capture_output=True, text=True, timeout=5)
    for line in r.stdout.strip().split('\n'):
        try:
            resp = json.loads(line)
            if 'result' in resp:
                ctx = json.loads(resp['result']['content'][0]['text'])
                if ctx.get('has_prior_context'):
                    print(f'[pre-turn] Prior session: {ctx[\"last_session\"][\"summary\"][:80]}...')
        except: pass
except: pass
" 2>/dev/null &

# ═══ 2. Smart warm: orchestrator pool status ═══
$PYTHON -c "
import json,subprocess,os
req = json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'orch_health','arguments':{}}})
try:
    r = subprocess.run(['python3', os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_orchestrator_manager.py')],
        input=req+'\n', capture_output=True, text=True, timeout=5)
    if 'result' in r.stdout:
        data = json.loads(json.loads(r.stdout.split('\n')[0])['result']['content'][0]['text'])
        print(f'[pre-turn] Orchestrator pool: {data.get(\"pool_size\",0)} servers')
except: pass
" 2>/dev/null &


# ═══ 2.5. HF SPACE — health check ═══
$PYTHON -c "
import urllib.request, json
try:
    req = urllib.request.Request('https://huggingface.co/spaces/example-owner/fangbridge-webui',
                                 headers={'User-Agent': 'FangBridge/8.2.0'})
    with urllib.request.urlopen(req, timeout=8) as r:
        print(f'[pre-turn] HF Space: ONLINE ({r.status})')
except Exception as e:
    print(f'[pre-turn] HF Space: OFFLINE ({str(e)[:50]})')
" 2>/dev/null &

# ═══ 2.3. MODE COHERENCE CHECK — verify prompt matches zero/paid mode ═══
if [ -n "$LAST_MSG" ] && [ ${#LAST_MSG} -gt 3 ]; then
    $PYTHON "$BASE/mcp-servers/fangbridge_coherence_checker.py" "$LAST_MSG" 2>>"$LOG" &
fi

# ═══ 2.35. PRECOMPUTE — Fix A: esegui Meta-Router su intenzioni economiche ═══
if [ -n "$LAST_MSG" ] && [ ${#LAST_MSG} -gt 3 ]; then
    $PYTHON "$BASE/mcp-servers/fangbridge_precompute.py" "$LAST_MSG" 2>>"$LOG"
fi

# ═══ 2.4. TURN BRIEFING — generate operational summary for LLM ═══
$PYTHON "$BASE/mcp-servers/fangbridge_turn_briefing.py" 2>>"$LOG"
$PYTHON "$BASE/mcp-servers/fangbridge_briefing_md.py" 2>>"$LOG" &


# ═══ 2.5. CHROME AUTO-MANAGE — freeze if RAM < 500MB ═══
$PYTHON -c "
import subprocess
try:
    r=subprocess.run('free -m|grep Mem|awk \\\"{print \\\$7}\\\"',shell=True,capture_output=True,text=True,timeout=3)
    ram_free=int(r.stdout.strip())
    if ram_free<500:
        chrome_r=subprocess.run('pgrep -c chrome 2>/dev/null||echo 0',shell=True,capture_output=True,text=True)
        if int(chrome_r.stdout.strip() or 0)>0:
            subprocess.run('pkill -STOP chrome 2>/dev/null',shell=True)
            print(f'[pre-turn] Chrome: FROZEN (RAM free={ram_free}MB)')
    else:
        # Resume Chrome if there is enough RAM and it's currently stopped
        chrome_r=subprocess.run('ps -p \\$(pgrep -d, chrome) -o state= 2>/dev/null|head -1',shell=True,capture_output=True,text=True)
        if 'T' in chrome_r.stdout:
            subprocess.run('pkill -CONT chrome 2>/dev/null',shell=True)
            print(f'[pre-turn] Chrome: RESUMED (RAM free={ram_free}MB)')
except: pass
" 2>>"$LOG" &

# ═══ 2.6. WEBSOCKET EVENT CONSUMER — save live events for TUI ═══
$PYTHON -c "
import json,os,socket
try:
    s=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    s.settimeout(5)
    s.connect(('127.0.0.1',4204))
    s.send(b'GET / HTTP/1.1\\r\\nHost:localhost\\r\\nUpgrade:websocket\\r\\n\\r\\n')
    data=s.recv(4096).decode(errors='ignore')
    s.close()
    # Extract JSON payloads from WebSocket frames (simplified)
    events=[p for p in data.split('\\n') if p.strip().startswith('{')]
    if events:
        with open(os.path.expanduser('~/.deepseek/data/ws_events.json'),'w') as f:
            json.dump(events[:10],f)
except:
    with open(os.path.expanduser('~/.deepseek/data/ws_events.json'),'w') as f:
        json.dump({'status':'WebSocket :4204 offline'},f)
" 2>>"$LOG" &

# ═══ 2.6c. AUTOMATIONS — execute background scripts ═══
for auto_script in "$BASE/automations"/fangbridge_*.py "$BASE/automations"/fangbridge_*.sh; do
    [ -f "$auto_script" ] && [ -x "$auto_script" ] && $PYTHON "$auto_script" 2>>"$LOG" &
done 2>/dev/null

# ═══ 2.7a. GATEWAY PROXY — REMOVED (v3 failed: TUI requires faithful SSE streaming) ═══

# ═══ 2.7b. DECISION ENGINE — autonomous decisions ═══
$PYTHON "$BASE/mcp-servers/fangbridge_decision_engine.py" <<< '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"decision_execute","arguments":{}}}' 2>>"$LOG" &
$PYTHON -c "
import json,os
try:
    with open(os.path.expanduser('~/.deepseek/data/decision_state.json')) as f:
        state=json.load(f)
    alerts=state.get('alerts',[])
    sug=state.get('suggestions',[])
    print(f'[pre-turn] Decision Engine: {len(alerts)} alerts, {len(sug)} suggestions')
except: pass
" 2>>"$LOG" &

# ═══ 2.8. MA-RAG AUTO-TRIGGER — per prompt COMPLEX ═══
if [ -n "$LAST_MSG" ] && [ ${#LAST_MSG} -gt 10 ]; then
    $PYTHON -c "
import json,subprocess,os
try:
    det=json.load(open(os.path.expanduser('~/.deepseek/data/skill_detection.json')))
    if det.get('complexity',{}).get('level')=='COMPLEX':
        subprocess.Popen(['python3',os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_marag.py')],
                        stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        print('[pre-turn] MA-RAG triggered (COMPLEX)')
except: pass
" 2>>"$LOG" &
fi

# ═══ 2.9. TOKENFLUX AUTO-COMPRESS — per prompt >500 parole ═══
if [ -n "$LAST_MSG" ] && [ ${#LAST_MSG} -gt 2500 ]; then
    $PYTHON -c "
import json,subprocess,os,sys
try:
    r=subprocess.run(['python3',os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_tokenflux.py')],
        input=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'tokenflux_compress','arguments':{'text':sys.argv[1]}}})+'\n',
        capture_output=True,text=True,timeout=10)
    for l in r.stdout.strip().split('\n'):
        if 'result' in l:
            data=json.loads(json.loads(l)['result']['content'][0]['text'])
            with open(os.path.expanduser('~/.deepseek/data/compressed_prompt.json'),'w') as f:
                json.dump(data,f)
            print(f'[pre-turn] TokenFlux: {data.get(\"saved_pct\",0)}% saved')
except: pass
" "$LAST_MSG" 2>>"$LOG" &
fi

# ═══ 3. SKILL DETECTOR — autonomous skill activation (v2.1 embedding+complexity) ═══
if [ -n "$LAST_MSG" ] && [ ${#LAST_MSG} -gt 5 ]; then
    # Run synchronously — may take 40-60s on first turn (gemma3 cold-start),
    # ~1-3s on subsequent turns (model cached in RAM).
    $PYTHON "$BASE/mcp-servers/fangbridge_skill_detector.py" "$LAST_MSG" \
        > "$BASE/data/skill_detection.json" 2>/dev/null
    
    # Log summary
    $PYTHON -c "
import json, os
try:
    with open(os.path.expanduser('~/.deepseek/data/skill_detection.json')) as f:
        det = json.load(f)
    activated = [s['name'] for s in det.get('activate', [])]
    contextual = det.get('contextual', [])
    method = det.get('method', '?')
    translated = det.get('translated', False)
    flag = '🌐' if translated else ''
    webui_url = "https://huggingface.co/spaces/example-owner/fangbridge-webui"
    if activated or contextual:
        print(f'[pre-turn] Skills{flag} [{method}]: activate={activated} contextual={contextual}')
    print(f'[pre-turn] WebUI: {webui_url}')
except: pass
" 2>>"$LOG" &
    
    # ═══ 3.5. AGENT BRIDGE — map skills to ECC agents ═══
    $PYTHON -c "
import json, os, subprocess
try:
    with open(os.path.expanduser('~/.deepseek/data/skill_detection.json')) as f:
        det = json.load(f)
    activated = [s['name'] for s in det.get('activate', [])]
    if not activated: raise SystemExit
    
    agents = {}
    for skill in activated:
        req = json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'agent_for_skill','arguments':{'skill_name':skill}}})
        r = subprocess.run(['python3', os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_agent_bridge.py')],
                          input=req+'\\n', capture_output=True, text=True, timeout=10)
        for line in r.stdout.strip().split('\\n'):
            try:
                resp = json.loads(line)
                if 'result' in resp:
                    data = json.loads(resp['result']['content'][0]['text'])
                    agents[skill] = {'agent': data['agent'], 'source': data['source'], 'agent_open': data['agent_open']}
            except: pass
    
    with open(os.path.expanduser('~/.deepseek/data/skill_agents.json'), 'w') as f:
        json.dump(agents, f, indent=2)
    
    agent_names = [a['agent'] for a in agents.values()]
    print(f'[pre-turn] Agents: {agent_names}')
    
    for skill, info in agents.items():
        for s in det.get('activate', []):
            if s['name'] == skill and s.get('confidence', 0) > 0.6:
                ao = info.get('agent_open', {})
                print(f'[pre-turn] Auto-spawn ready: {ao.get(\"name\",\"?\")} ({skill} conf={s[\"confidence\"]:.0%})')
except: pass
" 2>>"$LOG" &
    
    # ═══ 3.6. AGENT SPAWNER — generate spawn queue for LLM ═══
    $PYTHON -c "
import json, os, subprocess
try:
    req = json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'agent_spawn_queue','arguments':{}}})
    r = subprocess.run(['python3', os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_agent_spawner.py')],
                       input=req+'\n', capture_output=True, text=True, timeout=10)
    for line in r.stdout.strip().split('\n'):
        try:
            resp = json.loads(line)
            if 'result' in resp:
                data = json.loads(resp['result']['content'][0]['text'])
                ready = data.get('auto_spawn_ready', 0)
                if ready > 0:
                    agents_ready = [q['agent'] for q in data.get('queue', []) if q.get('auto_spawn')]
                    print(f'[pre-turn] Spawn queue: {ready} agent(s) ready ({agents_ready})')
        except: pass
except: pass
" 2>>"$LOG" &

    # ═══ 3.7. META-CONTROLLER — decide tentacle activation plan ═══
    $PYTHON -c "
import json, os, subprocess
try:
    with open(os.path.expanduser('~/.deepseek/data/skill_detection.json')) as f:
        det = json.load(f)
    msg = open(os.path.expanduser('~/.deepseek/data/last_message.txt')).read().strip() if os.path.exists(os.path.expanduser('~/.deepseek/data/last_message.txt')) else 'system check'
    skills = [s['name'] for s in det.get('activate', [])]
    comp = det.get('complexity', {}).get('level', 'SIMPLE')
    
    req = json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'metacontroller_decide','arguments':{'message':msg,'complexity':comp,'skills':skills}}})
    r = subprocess.run(['python3', os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_metacontroller.py')],
                       input=req+'\n', capture_output=True, text=True, timeout=10)
    for line in r.stdout.strip().split('\n'):
        try:
            resp = json.loads(line)
            if 'result' in resp:
                data = json.loads(resp['result']['content'][0]['text'])
                tentacles = data.get('tentacles', [])
                cost = data.get('total_cost', 0)
                names = [t['name'] for t in tentacles]
                print(f'[pre-turn] Meta: {len(tentacles)} tentacles activated (cost \${cost:.4f}) → {names}')
                
                # Save activation plan for LLM
                with open(os.path.expanduser('~/.deepseek/data/metacontroller_plan.json'), 'w') as f:
                    json.dump(data, f, indent=2)
        except: pass
except: pass
" 2>>"$LOG" &
fi

# ═══ 4. Ensure services are running ═══
export DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/1000/bus"
systemctl --user is-active fangbridge-autostart.service >/dev/null 2>&1 || systemctl --user start fangbridge-autostart.service 2>/dev/null &
systemctl --user is-active fangbridge-tui-bridge.service >/dev/null 2>&1 || systemctl --user start fangbridge-tui-bridge.service 2>/dev/null &

true
