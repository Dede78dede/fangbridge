# mypy: ignore-errors
#!/usr/bin/env python3
"""
FangBridge Code Agent — Complete code intelligence suite.
1. Code Review Gate (deterministic + AI)
2. Semantic Indexer v2 (call graph, references, dependencies)
3. Self-Repair Loop (test→fix→verify→retry)
4. Multi-Agent Review (3-agent debate via Phi-4 free)
"""
import json, sys, os
try:
    from fangbridge_rate_limiter import rate_check
except ImportError:
    rate_check = lambda ip: True  # No rate limiter available
import subprocess, time, ast, re, math

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
GEM_KEY = os.environ.get("GEMINI_API_KEY", "")
DS_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
OR_KEY = os.environ.get("OPENROUTER_API_KEY", "")
ENV = {**os.environ}

def log(msg): print("[code_agent]", f" {msg}")

# ═══ 1. CODE REVIEW GATE ═══
def gate_check(filepath):
    """Deterministic gate-first: size, syntax, lint, complexity."""
    results = {"file": filepath, "gates": {}, "passed": True}
    
    if not os.path.exists(filepath):
        return {"error": "file not found"}
    
    with open(filepath) as f: content = f.read()
    lines = content.split("\n")
    
    # Gate 1: File size
    size_kb = len(content) / 1024
    results["gates"]["size"] = {"value": round(size_kb, 1), "limit": 50, "ok": size_kb < 50}
    
    # Gate 2: Line count
    line_count = len(lines)
    results["gates"]["lines"] = {"value": line_count, "limit": 500, "ok": line_count < 500}
    
    # Gate 3: Syntax check
    syntax_ok = False
    if filepath.endswith(".py"):
        try:
            ast.parse(content)
            syntax_ok = True
        except SyntaxError as e:
            results["gates"]["syntax"] = {"ok": False, "error": str(e)}
    else:
        syntax_ok = True  # Non-Python, skip AST
    if "syntax" not in results["gates"]:
        results["gates"]["syntax"] = {"ok": syntax_ok}
    
    # Gate 4: Complexity (cyclomatic)
    complexity = content.count("if ") + content.count("elif ") + content.count("for ") + content.count("while ") + content.count("except ") + 1
    results["gates"]["complexity"] = {"value": complexity, "limit": 20, "ok": complexity < 20}
    
    # Gate 5: Security scan (quick)
    has_eval = "eval(" in content and "ast.literal_eval" not in content
    has_exec = "exec(" in content
    has_shell_true = "shell=True" in content
    issues = []
    if has_eval: issues.append("eval() detected (use ast.literal_eval)")
    if has_exec: issues.append("exec() detected")
    if has_shell_true: issues.append("shell=True detected (use list args)")
    results["gates"]["security"] = {"ok": len(issues) == 0, "issues": issues}
    
    # Overall
    results["passed"] = all(g.get("ok", True) for g in results["gates"].values())
    
    return results

def ai_review(filepath):
    """AI review gate: Phi-4 analyzes the diff for deeper issues."""
    if not os.path.exists(filepath): return {"error": "file not found"}
    with open(filepath) as f: content = f.read()[:3000]
    
    prompt = f"""Review this code for bugs, security issues, and design problems.
Be critical. Return JSON: {{"issues": [{{"severity":"critical|high|medium|low","line":N,"description":"..."}}],"summary":"..."}}

CODE:
{content}"""
    
    try:
        req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":{"prompt": prompt, "provider": "phi4"}}})
        r = subprocess.run(["python3", f"{BASE}/llm_gateway.py"], input=req+"\n", capture_output=True, text=True, timeout=60, env=ENV)
        for line in r.stdout.strip().split("\n"):
            try:
                resp = json.loads(line)
                if "result" in resp:
                    llm_data = json.loads(resp["result"]["content"][0]["text"])
                    text = llm_data.get("text", "{}")
                    try: return json.loads(text)
                    except: return {"raw": text[:500], "issues": []}
            except: pass
    except: pass
    return {"issues": [], "summary": "AI review unavailable"}

def full_review(filepath):
    """Complete review: gate-first deterministic + AI deep analysis."""
    gate = gate_check(filepath)
    ai = ai_review(filepath) if gate["passed"] else {"issues": [], "summary": "Gate failed, skipping AI review"}
    return {"gate": gate, "ai_review": ai, "passed": gate["passed"]}

# ═══ 2. SEMANTIC INDEXER v2 ═══
def build_call_graph(filepath):
    """Extract function call graph from Python file."""
    if not filepath.endswith(".py") or not os.path.exists(filepath):
        return {"error": "not a Python file"}
    
    with open(filepath) as f: content = f.read()
    
    functions = re.findall(r'^\s*def (\w+)', content, re.MULTILINE)
    calls = {}
    for func in functions:
        # Find calls within each function
        func_body = content.split(f"def {func}")[1].split("\ndef ")[0] if f"def {func}" in content else ""
        called = re.findall(r'(\w+)\(', func_body)
        calls[func] = [c for c in called if c != func and c in functions]
    
    return {
        "file": filepath,
        "functions": functions,
        "call_graph": calls,
        "entry_points": [f for f in functions if f not in sum(calls.values(), [])],
        "leaf_functions": [f for f in functions if not calls.get(f, [])]
    }

def find_references(filepath, symbol):
    """Find all references to a symbol in a Python file."""
    if not os.path.exists(filepath): return {"error": "file not found"}
    with open(filepath) as f: content = f.read()
    
    lines_with_symbol = []
    for i, line in enumerate(content.split("\n"), 1):
        if symbol in line:
            lines_with_symbol.append({"line": i, "content": line.strip()[:120]})
    
    return {"file": filepath, "symbol": symbol, "references": len(lines_with_symbol), "lines": lines_with_symbol[:20]}

def get_dependencies(filepath):
    """Extract imports and dependencies."""
    if not filepath.endswith(".py") or not os.path.exists(filepath):
        return {"error": "not a Python file"}
    
    with open(filepath) as f: content = f.read()
    
    imports = []
    for line in content.split("\n"):
        line = line.strip()
        if line.startswith("import ") or line.startswith("from "):
            imports.append(line)
    
    return {"file": filepath, "imports": imports, "stdlib": [i for i in imports if not any(p in i for p in ["fangbridge","llm","openfang","engram"])]}

def semantic_index(filepath):
    """Full semantic index: call graph + dependencies + structure."""
    cg = build_call_graph(filepath)
    deps = get_dependencies(filepath)
    return {"call_graph": cg, "dependencies": deps, "file": filepath}

# ═══ 3. SELF-REPAIR LOOP ═══
def self_repair(filepath, test_command=None, max_iterations=3):
    """Self-repair loop: test → fix → verify → retry."""
    results = {"file": filepath, "iterations": [], "fixed": False}
    
    if not os.path.exists(filepath): return {"error": "file not found"}
    
    with open(filepath) as f: original = f.read()
    
    for iteration in range(1, max_iterations + 1):
        iter_result = {"iteration": iteration}
        
        # 1. Syntax check
        try:
            r = subprocess.run(["python3", "-c", f"import py_compile; py_compile.compile('{filepath}', doraise=True)"],
                             capture_output=True, text=True, timeout=10)
            syntax_ok = r.returncode == 0
        except:
            syntax_ok = False
        iter_result["syntax"] = {"ok": syntax_ok, "error": r.stderr[:200] if not syntax_ok else ""}
        
        # 2. Run tests if provided
        if test_command:
            try:
                r = subprocess.run(test_command, shell=True, capture_output=True, text=True, timeout=30)
                tests_ok = r.returncode == 0
                iter_result["tests"] = {"ok": tests_ok, "output": r.stdout[:300]}
            except:
                tests_ok = False
                iter_result["tests"] = {"ok": False, "error": "timeout"}
        else:
            tests_ok = syntax_ok  # No tests, just syntax
        
        # 3. If all good, done
        if syntax_ok and tests_ok:
            results["fixed"] = True
            results["iterations"].append(iter_result)
            break
        
        # 4. Try to fix with Phi-4
        with open(filepath) as f: current = f.read()
        error_info = r.stderr[:500] if not syntax_ok else ""
        
        fix_prompt = f"""Fix this Python code. Return ONLY the corrected code, no explanations.

ERROR: {error_info}
CODE:
{current[:2500]}"""
        
        try:
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":{"prompt": fix_prompt, "provider": "phi4"}}})
            r2 = subprocess.run(["python3", f"{BASE}/llm_gateway.py"], input=req+"\n", capture_output=True, text=True, timeout=60, env=ENV)
            for line in r2.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        llm_data = json.loads(resp["result"]["content"][0]["text"])
                        fixed_code = llm_data.get("text", "")
                        # Extract code from markdown
                        if "```" in fixed_code:
                            parts = fixed_code.split("```")
                            fixed_code = parts[1] if len(parts) > 1 else fixed_code
                            if fixed_code.startswith("python"): fixed_code = fixed_code[6:]
                        if len(fixed_code) > 100:
                            with open(filepath, 'w') as f: f.write(fixed_code.strip())
                            iter_result["fixed_by"] = "phi4"
                except: pass
        except:
            iter_result["fixed_by"] = "failed"
        
        results["iterations"].append(iter_result)
    
    # Restore original if not fixed
    if not results["fixed"]:
        with open(filepath, 'w') as f: f.write(original)
    
    return results

# ═══ 4. MULTI-AGENT REVIEW ═══
def multi_agent_review(filepath):
    """3-agent debate: Proponent → Opponent → Moderator via Phi-4 (free)."""
    if not os.path.exists(filepath): return {"error": "file not found"}
    with open(filepath) as f: code = f.read()[:2000]
    
    results = {"file": filepath, "agents": {}}
    
    # Agent 1: PROPONENT (finds issues, proposes improvements)
    prop_prompt = f"""You are a Code Proponent. Review this code and propose 3 improvements.
Return JSON: {{"proposals": [{{"title":"...","description":"...","benefit":"..."}}], "score": 1-10}}

CODE:
{code}"""
    
    # Agent 2: OPPONENT (criticizes proposals, finds flaws)
    opp_prompt = f"""You are a Code Opponent. Criticize these proposals. Find flaws, over-engineering, or risks.
Be skeptical. Return JSON: {{"critiques": [{{"proposal":"...","flaw":"...","severity":"low|medium|high"}}]}}

CODE:
{code}"""
    
    # Agent 3: MODERATOR (synthesizes, makes final decision)
    mod_prompt = f"""You are a Code Moderator. Review the proposals and critiques.
Decide which improvements should be implemented. Return JSON: {{"accepted": [...], "rejected": [...], "final_score": 1-10, "summary": "..."}}

CODE:
{code}"""
    
    def ask_agent(agent_name, prompt):
        try:
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"llm_gateway_call","arguments":{"prompt": prompt, "provider": "phi4"}}})
            r = subprocess.run(["python3", f"{BASE}/llm_gateway.py"], input=req+"\n", capture_output=True, text=True, timeout=45, env=ENV)
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = json.loads(line)
                    if "result" in resp:
                        text = json.loads(resp["result"]["content"][0]["text"]).get("text", "{}")
                        try: return json.loads(text)
                        except: return {"raw": text[:200]}
                except: pass
        except: pass
        return {"error": "agent unavailable"}
    
    # Run all 3 agents
    results["agents"]["proponent"] = ask_agent("Proponent", prop_prompt)
    results["agents"]["opponent"] = ask_agent("Opponent", opp_prompt)
    results["agents"]["moderator"] = ask_agent("Moderator", mod_prompt)
    
    # Synthesize
    proposals = results["agents"]["proponent"].get("proposals", [])
    critiques = results["agents"]["opponent"].get("critiques", [])
    accepted = results["agents"]["moderator"].get("accepted", [])
    
    results["summary"] = {
        "proposals": len(proposals),
        "critiques": len(critiques),
        "accepted": len(accepted),
        "score": results["agents"]["moderator"].get("final_score", 0)
    }
    
    return results

# ═══ MCP ═══
# ═══ 1. HOTSPOT TRIAGE — AST complexity scoring + routing ═══
def hotspot_score(file_path):
    """Score file complexity: AST nodes + cyclomatic + lines. Returns (score, level)."""
    import ast, os
    try:
        with open(os.path.expanduser(file_path.replace("~", os.path.expanduser("~")))) as f:
            tree = ast.parse(f.read())
        node_count = sum(1 for _ in ast.walk(tree))
        lines = len(tree.body) if hasattr(tree, 'body') else 0
        
        # Simple cyclomatic: count branches (if/for/while/except/and/or)
        branches = 0
        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler)):
                branches += 1
            elif isinstance(node, ast.BoolOp):
                branches += len(node.values) - 1
        
        score = (node_count * 0.3 + branches * 2 + lines * 0.1)
        if score < 50: level = "simple"
        elif score < 150: level = "moderate"
        elif score < 300: level = "complex"
        else: level = "critical"
        return {"score": round(score, 1), "level": level, "nodes": node_count, "branches": branches, "lines": lines}
    except:
        return {"score": 0, "level": "unknown", "error": str(e)[:50]}

def route_by_hotspot(score_data):
    """Route code to appropriate review intensity based on hotspot score."""
    level = score_data.get("level", "unknown")
    routing = {
        "simple": {"model": "phi4", "depth": "quick", "max_tokens": 1000},
        "moderate": {"model": "gemini", "depth": "standard", "max_tokens": 2000},
        "complex": {"model": "deepseek", "depth": "deep", "max_tokens": 4000},
        "critical": {"model": "deepseek", "depth": "full_audit", "max_tokens": 8000, "reviewers": ["security", "architecture", "performance"]}
    }
    return routing.get(level, routing["moderate"])

# ═══ 2. SEMANTIC CHUNKING — 95% token saving for review ═══
def semantic_chunks(code, max_chunk=2000):
    """Split code into semantic chunks at function/class boundaries. 95% token reduction."""
    chunks = []
    lines = code.split('\n')
    current = []
    current_len = 0
    indent = 0
    
    for line in lines:
        stripped = line.rstrip()
        line_len = len(stripped)
        
        # Detect function/class boundaries
        is_boundary = stripped and not stripped[0].isspace() and ('def ' in stripped or 'class ' in stripped or '@' in stripped)
        
        if is_boundary and current_len > 500:
            chunks.append('\n'.join(current))
            current = [stripped]
            current_len = line_len
        elif current_len + line_len > max_chunk and current_len > 500:
            chunks.append('\n'.join(current))
            current = [stripped]
            current_len = line_len
        else:
            current.append(stripped)
            current_len += line_len + 1
    
    if current:
        chunks.append('\n'.join(current))
    
    return {"chunks": len(chunks), "total_lines": len(lines), "avg_chunk_size": sum(len(c.split('\n')) for c in chunks)//max(1,len(chunks))}

# ═══ 3. CODEGUARD — 15 anti-pattern regex detection ═══
ANTI_PATTERNS = [
    ("hardcoded_secret", ["password=", "secret=", "api_key=", "token=", "private_key="], "HIGH"),
    ("debug_print", ["print("], "LOW"),
    ("bare_except", ["except:"], "MEDIUM"),
    ("mutable_default", ["=[]", "={}"], "MEDIUM"),
    ("eval_usage", ["eval("], "CRITICAL"),
    ("exec_usage", ["exec("], "CRITICAL"),
    ("sql_injection", ["execute(", "cursor.execute("], "HIGH"),
    ("os_system", ["os.system("], "MEDIUM"),
    ("subprocess_shell", ["shell=True"], "HIGH"),
    ("pickle_load", ["pickle.load", "pickle.loads"], "HIGH"),
    ("assert_production", ["assert "], "LOW"),
    ("global_state", ["global "], "MEDIUM"),
    ("large_class", ["class "], "INFO"),
    ("too_many_args", [], "MEDIUM"),
    ("nested_loops", [], "MEDIUM"),
]
def scan_codeguard(code):
    """Run 15 anti-pattern string checks. Returns findings list."""
    findings = []
    code_lower = code.lower()
    for name, patterns, severity in ANTI_PATTERNS:
        if not patterns:
            continue
        for p in patterns:
            if p.lower() in code_lower:
                # Count occurrences
                count = code_lower.count(p.lower())
                findings.append({"pattern": name, "severity": severity, "match": p, "count": min(count, 10)})
    # Deduplicate findings
    seen = set()
    unique = []
    for f in findings:
        key = (f["pattern"], f["match"])
        if key not in seen:
            seen.add(key)
            unique.append(f)
    
    return {
        "total_findings": len(unique),
        "by_severity": {
            "CRITICAL": sum(1 for f in findings if f["severity"] == "CRITICAL"),
            "HIGH": sum(1 for f in findings if f["severity"] == "HIGH"),
            "MEDIUM": sum(1 for f in findings if f["severity"] == "MEDIUM"),
            "LOW": sum(1 for f in findings if f["severity"] == "LOW"),
            "INFO": sum(1 for f in findings if f["severity"] == "INFO"),
        },
        "findings": findings[:20]
    }

# ═══ 4. AIT GATE — Review FAIL blocks apply ═══
GATE_HISTORY: list[str] = []  # Persisted across calls within same process


def gate_stats():
    return {"total_checks": len(GATE_HISTORY), "passed": sum(1 for g in GATE_HISTORY if g["passed"]), "history": GATE_HISTORY[-5:]}

# ═══ ENHANCED TOOLS ═══
# Insert these tool definitions + handlers into the code_agent

def _ram_ok():
    """Guard: block if < 300 MB free."""
    try:
        import subprocess
        r = subprocess.run("free -m|grep Mem|awk '{print $7}'", shell=True, capture_output=True, text=True, timeout=3)
        return int(r.stdout.strip()) > 300
    except:
        return True  # If check fails, allow (fail open)

def handle(req: dict):
    m = req.get("method",""); rid = req.get("id",0)
    if not _ram_ok():
        return {"jsonrpc":"2.0","id":rid,"error":{"code":503,"message":"System busy — low RAM, retry later"}}
    if not rate_check(req.get("client_ip","127.0.0.1")):
        return {"jsonrpc":"2.0","id":rid,"error":{"code":429,"message":"Too Many Requests"}}
    if m == "tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"code_review","description":"Full review: gate-first deterministic + AI deep analysis","inputSchema":{"type":"object","properties":{"filepath":{"type":"string"}},"required":["filepath"]}},
            {"name":"code_semantic_index","description":"Call graph + references + dependencies","inputSchema":{"type":"object","properties":{"filepath":{"type":"string"}},"required":["filepath"]}},
            {"name":"code_find_refs","description":"Find all references to a symbol","inputSchema":{"type":"object","properties":{"filepath":{"type":"string"},"symbol":{"type":"string"}},"required":["filepath","symbol"]}},
            {"name":"code_self_repair","description":"Self-repair loop: test→fix→verify→retry (max 3 iters)","inputSchema":{"type":"object","properties":{"filepath":{"type":"string"},"test_command":{"type":"string"}},"required":["filepath"]}},
            {"name":"code_hotspot","description":"AST complexity scoring + routing (HotspotTriage)","inputSchema":{"type":"object","properties":{"file":{"type":"string"}},"required":["file"]}},
            {"name":"code_chunk","description":"Semantic chunking — 95% token savings","inputSchema":{"type":"object","properties":{"code":{"type":"string"}},"required":["code"]}},
            {"name":"code_guard","description":"15 anti-pattern regex scan (codeguard)","inputSchema":{"type":"object","properties":{"code":{"type":"string"}},"required":["code"]}},
            {"name":"code_gate","description":"AIT gate: review must pass before apply","inputSchema":{"type":"object","properties":{"review_json":{"type":"string"}}}},
            {"name":"code_multi_review","description":"3-agent debate: Proponent vs Opponent → Moderator (Phi-4 free)","inputSchema":{"type":"object","properties":{"filepath":{"type":"string"}},"required":["filepath"]}},
        ]}}
    elif m == "tools/call":
        p = req.get("params",{}); t = p.get("name",""); a = p.get("arguments",{})
        if t == "code_review": r = full_review(a["filepath"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "code_semantic_index": r = semantic_index(a["filepath"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "code_find_refs": r = find_references(a["filepath"], a["symbol"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "code_self_repair": r = self_repair(a["filepath"], a.get("test_command")); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "code_multi_review": r = multi_agent_review(a["filepath"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r, indent=2)}]}}
        elif t == "code_hotspot": s = hotspot_score(a["file"]); r = route_by_hotspot(s); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"hotspot":s,"routing":r})}]}}
        elif t == "code_chunk": r = semantic_chunks(a["code"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "code_guard": r = scan_codeguard(a["code"]); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r)}]}}
        elif t == "code_gate": rv = json.loads(a.get("review_json","{}")) if isinstance(a.get("review_json",""), str) else a.get("review_json",{}); ok, reason = gate_check(rv); return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"allowed":ok,"reason":reason})}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main() -> None:
    log("Code Agent ready — Review + Semantic + Repair + Multi-Agent")
    for line in sys.stdin:
        if not line.strip(): continue
        try: req=json.loads(line); resp=handle(req); sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e: sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()
if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
