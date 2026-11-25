#!/bin/bash
# FangBridge Post-Turn Hook — Auto-save context + Skill cleanup after each exchange.
# Runs in background (< 2s) after every DeepSeek TUI turn.

set -e
BASE="$HOME/.deepseek"
PYTHON="python3"
LOG="$BASE/logs/hooks/post-turn.log"
mkdir -p "$(dirname "$LOG")"

# ═══ 1. Save to FangBridge Memory (semantic search) ═══
$PYTHON -c "
import subprocess,json,os,time
req=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'memory_store','arguments':{'content':f'[turn {int(time.time())}] Context saved by post-turn hook','collection':'observation','tags':['auto-save','post-turn']}}})
try:
    r=subprocess.run(['python3',os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_memory.py')],input=req+'\\n',capture_output=True,text=True,timeout=8,env={**os.environ})
    for line in r.stdout.strip().split('\\n'):
        try:
            resp=json.loads(line)
            if 'result' in resp:
                d=json.loads(resp['result']['content'][0]['text'])
                if d.get('stored'):
                    print(f'[post-turn] memory saved: {d.get(\"id\",\"?\")}')
        except: pass
except Exception as e:
    print(f'[post-turn] memory error: {str(e)[:80]}')
" 2>>"$LOG" &

# ═══ 2. Save to Engram (cross-session persistence) ═══
if [ -x /home/linuxbrew/.linuxbrew/bin/engram ]; then
    /home/linuxbrew/.linuxbrew/bin/engram save \
        "Turn $(date +%H:%M:%S)" \
        "Post-turn hook auto-save at $(date -Iseconds)" \
        --type interaction --scope project 2>/dev/null &
fi

# ═══ 3. Trigger memory snapshot (every 10 turns via counter file) ═══
COUNTER_FILE="$BASE/data/.turn_counter"
COUNT=$(cat "$COUNTER_FILE" 2>/dev/null || echo 0)
COUNT=$((COUNT + 1))
echo "$COUNT" > "$COUNTER_FILE"

if [ $((COUNT % 10)) -eq 0 ]; then
    $PYTHON -c "
import subprocess,json,os
req=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'memory_stats','arguments':{}}})
r=subprocess.run(['python3',os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_memory.py')],input=req+'\\n',capture_output=True,text=True,timeout=8)
for line in r.stdout.strip().split('\\n'):
    try:
        resp=json.loads(line)
        if 'result' in resp:
            s=json.loads(resp['result']['content'][0]['text'])
            with open(os.path.expanduser('~/.deepseek/data/.memory_snapshot.json'),'w') as f:
                json.dump({'ts':__import__('time').time(),'total':s.get('total',0),'hip':s.get('hippocampal',0),'neo':s.get('neocortical',0)},f)
    except: pass
" 2>>"$LOG" &
fi

# ═══ 4. SKILL TRACKER — unload used skills IMMEDIATELY after each turn ═══
$PYTHON -c "
import json,subprocess,os
req=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'skill_tracker_unload_used','arguments':{}}})
try:
    r=subprocess.run(['python3',os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_skill_tracker.py')],
        input=req+'\\n',capture_output=True,text=True,timeout=5)
    for line in r.stdout.strip().split('\\n'):
        try:
            resp=json.loads(line)
            if 'result' in resp:
                d=json.loads(resp['result']['content'][0]['text'])
                unloaded = d.get('unloaded',[])
                if unloaded:
                    print(f'[post-turn] Skills scaricate: {unloaded} (~{d.get(\"tokens_freed\",0)} token liberati, totale salvati: ~{d.get(\"total_saved\",0)})')
        except: pass
except Exception as e:
    print(f'[post-turn] skill_tracker error: {str(e)[:80]}')
" 2>>"$LOG" &

# ═══ 5. AUTONOMOUS EXECUTOR — run metacontroller plan tentacles ═══
$PYTHON -c "
import json,subprocess,os
req=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'autonomous_execute','arguments':{}}})
try:
    r=subprocess.run(['python3',os.path.expanduser('~/.deepseek/mcp-servers/fangbridge_autonomous_executor.py')],
        input=req+'\\n',capture_output=True,text=True,timeout=45)
    for line in r.stdout.strip().split('\\n'):
        try:
            resp=json.loads(line)
            if 'result' in resp:
                d=json.loads(resp['result']['content'][0]['text'])
                print(f'[post-turn] Autonomous: {d.get(\"executed\",0)} tentacles executed')
        except: pass
except Exception as e:
    print(f'[post-turn] autonomous error: {str(e)[:80]}')
" 2>>"$LOG" &

# ═══ 5.5 RULE LEARNER — extract rules from recent interactions ═══
if [ -f "$BASE/automations/rule_learner.py" ]; then
    $PYTHON "$BASE/automations/rule_learner.py" 2>>"$LOG" &
fi

# ═══ 6. Ensure idle detector is running (first time only) ═══
IDLE_MARKER="$BASE/data/.idle_detector_started"
if [ ! -f "$IDLE_MARKER" ]; then
    systemctl --user daemon-reload 2>/dev/null
    systemctl --user start fangbridge-idle 2>/dev/null &
    touch "$IDLE_MARKER"
    echo "[post-turn] idle detector auto-started" >> "$LOG" 2>/dev/null
fi

true
