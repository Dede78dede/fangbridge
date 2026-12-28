# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Live Dashboard v2 — Real-time idle monitor."""
import json
import sys
import time
import urllib.request

SSE="http://localhost:4203/status";R=3
C={'c':"\033[1;36m","y":"\033[1;33m","r":"\033[1;31m","g":"\033[32m","d":"\033[90m","x":"\033[0m"}
def fetch():
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(SSE),timeout=3).read())
    except: return None
def render(d):
    sys.stdout.write("\033[2J\033[H")
    n=time.strftime("%H:%M:%S");o=[]
    o.append(C["c"]+"="*50+C["x"])
    o.append(C["c"]+"  FangBridge Live v2 — "+n+C["x"])
    o.append(C["c"]+"="*50+C["x"]);o.append("")
    if not d:
        o.append(C["r"]+"  SSE bridge offline :4202"+C["x"])
    else:
        o.append(C["y"]+"[System]"+C["x"])
        o.append(f"  RAM: {d.get('ram','?')}  Disk: {d.get('disk','?')}")
        o.append(f"  Uptime: {d.get('uptime','?')}  Swappiness: {d.get('swappiness','?')}")
        o.append("")
        m=d.get("memory",{})
        o.append(C["y"]+"[Memory v6]"+C["x"])
        o.append(f"  Total:{m.get('total',0)} Hip:{m.get('hippocampal',0)} Neo:{m.get('neocortical',0)} Link:{m.get('hebbian',0)} Embed:{m.get('cache_persisted',0)}")
        o.append("")
        o.append(C["y"]+"[MCP]"+C["x"])
        o.append(f"  Servers: {d.get('mcp','?')} FB + 4 ext = {d.get('mcp',0)+4} total")
        o.append("  Gateway: v11 async | LLM: 7 free / 9 total")
        o.append("")
        on_icon=C["g"]+"ONLINE"+C["x"] if d.get("online")=="YES" else C["r"]+"OFFLINE"+C["x"]
        o.append(C["y"]+"[Network]"+C["x"])
        o.append(f"  Status: {on_icon}  DNS: {d.get('dns','?')}")
        o.append("")
        o.append(C["y"]+"[Engram]"+C["x"])
        o.append(f"  Observations: {d.get('engram',0)}")
        o.append("")
        of_data=d.get("openfang",{})
        o.append(C["y"]+"[OpenFang]"+C["x"])
        if of_data.get("available"):
            o.append(f"  Tools: {of_data.get('tools',0)}  Status: "+C["g"]+"ONLINE"+C["x"])
        else:
            o.append("  Status: "+C["r"]+"OFFLINE"+C["x"])
        o.append("")
        o.append(C["y"]+"[Timers]"+C["x"])
        timers=d.get("timers",{})
        active=0
        for k,v in timers.items():
            n=k.replace("fangbridge-","").replace(".timer","")
            ic=C["g"]+"ACTIVE"+C["x"] if v=="active" else C["r"]+"DOWN"+C["x"]
            if v=="active": active+=1
            o.append(f"  {ic}  {n}")
        o.append("")
        o.append(C["c"]+f"  Active: {active}/{len(timers)} timers, {d.get('mcp',0)} MCP, {d.get('engram',0)} Engram obs"+C["x"])
    o.append(C["d"]+f"  [Refresh:{R}s | Ctrl+C exit]"+C["x"])
    sys.stdout.write("\n".join(o)+"\n");sys.stdout.flush()
def main() -> None:
    while True:
        try: d=fetch();render(d);time.sleep(R)
        except KeyboardInterrupt: print("\nStopped");break
        except: time.sleep(R)
if __name__=="__main__": main()