#!/usr/bin/env python3
"""FangBridge Structured Memory Compression — HCM-compliant with cross-validation.
Replaces blob-based compaction with JSON-structured memory and automatic discrepancy detection."""
import json, sys, os, hashlib, time, subprocess

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
SRC = os.path.expanduser("~/.deepseek/src")
sys.path.insert(0, SRC)

SCHEMA = {
    "obiettivo_principale": "",
    "decisioni_prese": [],       # [{decisione, motivazione, timestamp}]
    "vincoli": [],               # ["React solo se progetto piccolo"]
    "preferenze_utente": [],     # ["Risposte concise", "Italiano"]
    "task_aperti": [],           # [{id, descrizione, stato, priorità}]
    "errori_noti": [],           # ["auto_learn import error"]
    "prossimi_passi": [],
    "ancore": [],                # ["msg_123", "msg_456"]
    "note_da_verificare": [],    # ["possibile discrepanza su scelta libreria"]
}

def compress_to_structured(raw_messages: list[str], existing: dict = None) -> dict:
    """Compress raw messages into structured memory with cross-validation."""
    base = existing if existing else SCHEMA.copy()
    
    # Use Ollama to extract structured fields
    prompt = f"""Analizza questi messaggi e aggiorna la memoria strutturata.
Output SOLO JSON con questi campi:
{json.dumps(SCHEMA, indent=2, ensure_ascii=False)}

Messaggi da analizzare:
{chr(10).join(raw_messages[:5])}

Memoria esistente:
{json.dumps(base, indent=2, ensure_ascii=False) if base else "nessuna"}

Restituisci SOLO il JSON aggiornato. Non aggiungere testo."""
    
    try:
        import urllib.request
        data = json.dumps({"model":"qwen2.5:0.5b","prompt":prompt,"stream":False}).encode()
        req = urllib.request.Request("http://localhost:11434/api/generate", data=data,
                                     headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
            response = resp.get("response","{}")
            # Try to extract JSON block
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0]
            elif "{" in response:
                start = response.index("{")
                end = response.rindex("}") + 1
                response = response[start:end]
            updated = json.loads(response)
            return updated
    except Exception as e:
        # Fallback: hash-based dedup only
        for msg in raw_messages:
            if msg and len(msg) > 20:
                h = hashlib.sha256(msg.encode()).hexdigest()[:8]
                if h not in str(base.get("decisioni_prese",[])):
                    base["decisioni_prese"].append({"decisione":msg[:100],"timestamp":time.strftime("%H:%M")})
        return base

def cross_validate(structured: dict, original_messages: list[str]) -> list[str]:
    """Cross-validate structured memory against original messages.
    Returns list of discrepancies to flag for user review."""
    discrepancies = []
    flat_original = " ".join(original_messages).lower()
    
    # Check decisions
    for d in structured.get("decisioni_prese",[]):
        decision = d.get("decisione","").lower()[:30]
        if decision and decision not in flat_original:
            discrepancies.append(f"Decisione '{d.get('decisione','')[:60]}' non trovata nei messaggi originali. Possibile allucinazione.")
    
    # Check constraints
    for v in structured.get("vincoli",[]):
        if v.lower()[:20] not in flat_original:
            discrepancies.append(f"Vincolo '{v[:60]}' potrebbe essere stato inventato durante la compressione.")
    
    # Check tasks
    for t in structured.get("task_aperti",[]):
        desc = t.get("descrizione","").lower()[:30]
        if desc and desc not in flat_original:
            discrepancies.append(f"Task '{t.get('descrizione','')[:60]}' non ha corrispondenza nei messaggi.")
    
    return discrepancies

def handoff_report(structured: dict, hot_queue: list[str], discrepancies: list[str]) -> str:
    """Generate handoff report for user validation."""
    lines = ["# 📋 HANDOFF REPORT — FangBridge HCM",""]
    if discrepancies:
        lines.append("## ⚠️ DISCREPANZE RILEVATE (validazione incrociata)")
        for d in discrepancies:
            lines.append(f"- {d}")
        lines.append("")
    lines.append("## 🎯 Obiettivo Principale")
    lines.append(structured.get("obiettivo_principale","non definito"))
    lines.append("")
    lines.append("## ✅ Task Aperti")
    for t in structured.get("task_aperti",[]):
        status_icon = {"da_fare":"⬜","in_corso":"🔄","bloccato":"🔒","completato":"✅"}.get(t.get("stato",""),"❓")
        lines.append(f"- {status_icon} [{t.get('priorità','media')}] {t.get('descrizione','')}")
    lines.append("")
    lines.append("## 📝 Decisioni Prese")
    for d in structured.get("decisioni_prese",[]):
        lines.append(f"- {d.get('decisione','')} ({d.get('timestamp','')})")
    lines.append("")
    lines.append("## 🔒 Vincoli")
    for v in structured.get("vincoli",[]):
        lines.append(f"- {v}")
    lines.append("")
    lines.append("## ⚡ Prossimi Passi")
    for p in structured.get("prossimi_passi",[]):
        lines.append(f"- {p}")
    lines.append("")
    lines.append("---")
    lines.append(f"*Report generato: {time.strftime('%Y-%m-%d %H:%M:%S')}*")
    return "\n".join(lines)

def hcm_compress(raw_messages: list[str]) -> dict:
    """Full HCM compression cycle."""
    structured = compress_to_structured(raw_messages)
    discrepancies = cross_validate(structured, raw_messages)
    report = handoff_report(structured, raw_messages, discrepancies)
    
    # Save checkpoint
    ckpt_dir = os.path.expanduser("~/.deepseek/data/checkpoints")
    os.makedirs(ckpt_dir, exist_ok=True)
    ckpt_id = f"ckpt_{int(time.time())}"
    ckpt_data = {"id":ckpt_id,"structured":structured,"discrepancies":discrepancies,"timestamp":time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(f"{ckpt_dir}/{ckpt_id}.json","w") as f:
        json.dump(ckpt_data, f, indent=2, ensure_ascii=False)
    
    return {"structured":structured,"discrepancies":discrepancies,"report":report[:500],"checkpoint_id":ckpt_id}

def handle(req: dict) -> dict:
    method = req.get("method",""); params = req.get("params",{}); rid = req.get("id",1)
    if method == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"hcm_compress","description":"HCM structured compression with cross-validation. Converts messages to JSON-structured memory, validates against originals, generates handoff report. 0 pay token (uses Ollama).",
             "inputSchema":{"type":"object","properties":{"messages":{"type":"array","items":{"type":"string"},"description":"List of messages to compress"}},"required":["messages"]}},
        ]}}
    if method == "tools/call" and params.get("name") == "hcm_compress":
        result = hcm_compress(params.get("arguments",{}).get("messages",[]))
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(result,indent=2,ensure_ascii=False)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
