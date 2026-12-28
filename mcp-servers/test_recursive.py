#!/usr/bin/env python3
"""Test fang_recursive: analisi config CodeWhale + docs + FangBridge.
Esegue il recursive loop via MCP e stampa il risultato finale."""
import json
import os
import subprocess
import time

MR = os.path.expanduser("~/.deepseek/mcp-servers/fangbridge_meta_router.py")

def call(tool, args, timeout=300):
    lines = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                    "clientInfo": {"name": "t", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": tool, "arguments": args}},
    ]
    payload = "".join(json.dumps(l) + "\n" for l in lines)
    try:
        r = subprocess.run(["python3", MR], input=payload,
                           capture_output=True, text=True, timeout=timeout,
                           env=dict(os.environ, PYTHONWARNINGS="ignore"))
    except subprocess.TimeoutExpired:
        return {"_error": "TIMEOUT test (300s)"}
    for line in (r.stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            resp = json.loads(line)
        except json.JSONDecodeError:
            continue
        if resp.get("id") == 2 and "result" in resp:
            text = resp["result"]["content"][0]["text"]
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return {"_raw": text}
        if resp.get("id") == 2 and "error" in resp:
            return {"_error": str(resp["error"])[:150]}
    return {"_error": (r.stderr or "")[:150]}

# ═══ CONTESTO: config + settings + facts documentazione ufficiale ═══
cfg = open(os.path.expanduser("~/.codewhale/config.toml")).read()
stg = open(os.path.expanduser("~/.codewhale/settings.toml")).read()

CONTEXT = (
    "CONFIG.TOML (codewhale):\n" + cfg + "\n\nSETTINGS.TOML:\n" + stg + "\n\n"
    "FATTI DOCUMENTAZIONE UFFICIALE CODEWHALE (verificati online):\n"
    "- 11 eventi hook (session_start, message_submit, tool_call_before, tool_call_after, "
    "shell_env, turn_end, subagent_spawn, subagent_complete, mode_change, on_error, +1); "
    "3 sono steering: message_submit (riscrive il messaggio), tool_call_before (gating), shell_env.\n"
    "- Auto mode: 'codewhale --model auto' = routing Flash pre-turn per scegliere modello+thinking.\n"
    "- Provider custom OpenAI-compatibili via [providers.nome] con kind=openai-compatible + base_url; "
    "selezionabili con --provider o AgentProfile (Fleet).\n"
    "- Per-project overlay: <workspace>/.codewhale/config.toml (model, reasoning_effort, "
    "approval_policy, sandbox_mode, notes_path, max_subagents, allow_shell).\n"
    "- Snapshot workspace: [snapshot] + [snapshots] enabled/max_age_days/max_workspace_gb.\n"
    "- [context] cycle_threshold/l1..l3 thresholds + seam_model per compattazione a livelli.\n"
    "- [workshop] large_output_threshold_tokens + per-tool thresholds (exec_shell 2048, grep 2048, web_search 8192).\n"
    "- [memory] enabled, [notifications] include_summary/method/threshold_secs.\n"
    "- Constitution: /constitution (o /law) — status/preview/review/repo/explain/edit/posture.\n"
    "- /hooks list + /hooks events; /config audit (colonna 'Command / reason' come fonte di verità).\n"
    "- /setup constitution-first; telemetry; updates channel stable; session auto_restore max 20.\n"
    "- FangBridge: gateway 31 provider (26 free), Meta-Router 9 tool (fang_call/pipe/debate/skills/"
    "health/help/status/errors/recursive), decision engine, RAG locale, sympy, websearch ddgs, "
    "hook message_submit attivo (Fix A), test suite 12/12 PASS."
)

TASK = ("Analizza la configurazione CodeWhale e l'architettura FangBridge. Individua: "
        "1) miglioramenti di configurazione applicabili subito, "
        "2) funzionalità native di CodeWhale non ancora sfruttate, "
        "3) come FangBridge può sfruttarle. Rispondi con elenco puntato, concreto e numerato.")

print("Avvio fang_recursive... (decompose + execute parallelo + synthesize, €0)")
t0 = time.time()
result = call("fang_recursive", {"task": TASK, "context": CONTEXT, "max_depth": 2})
elapsed = round(time.time() - t0, 1)

print("\n" + "=" * 70)
if "_error" in result:
    print("ERRORE:", result["_error"])
elif "_raw" in result:
    print("RAW:", result["_raw"][:800])
else:
    print("method:", result.get("method"))
    print("sottotask:", result.get("subtasks"), "| completati:", result.get("completed"))
    print("latenza:", result.get("latency_ms", elapsed * 1000), "ms | cost:", result.get("cost"))
    if result.get("errors"):
        print("errori parziali:", result["errors"])
    print("\n--- RISULTATO FINALE ---\n")
    print(result.get("text", "")[:3500])
print("=" * 70)
