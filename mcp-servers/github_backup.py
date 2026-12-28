# mypy: ignore-errors
#!/usr/bin/env python3
"""GitHub Backup — Auto-push config files to private repo."""
import json
import os
import subprocess
import sys

REPO_DIR = os.path.expanduser("~/.deepseek/backup-repo")
CONFIG_FILES = [
    "~/.deepseek/config.toml",
    "~/.deepseek/mcp.json",
    "~/.deepseek/memory.md",
    "~/.deepseek/global.md",
    "~/Desktop/key deepseek/API-KEYS-REGISTRY.txt",
]
GITHUB_TOKEN = os.environ.get("FANGBRIDGE_GITHUB_TOKEN", "")

def run(cmd, cwd=None):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=cwd)

def backup():
    os.makedirs(REPO_DIR, exist_ok=True)

    # Init git if needed
    if not os.path.exists(f"{REPO_DIR}/.git"):
        run("git init", REPO_DIR)
        run(f"git remote add origin https://oauth2:{GITHUB_TOKEN}@github.com/example-owner/fangbridge-config.git", REPO_DIR)

    # Copy config files
    for f in CONFIG_FILES:
        src = os.path.expanduser(f)
        if os.path.exists(src):
            dst = os.path.join(REPO_DIR, os.path.basename(src))
            with open(src) as sf: content = sf.read()
            # Sanitize keys
            for secret in [GITHUB_TOKEN, "sk-", "AIza", "AQ.", "csk-", "xai-", "sk-proj-", "sk-or-"]:
                import re
                content = re.sub(rf'{re.escape(secret)}[a-zA-Z0-9_-]+', f'{secret}REDACTED', content)
            with open(dst, 'w') as df: df.write(content)

    # Commit & push
    run("git add -A", REPO_DIR)
    run(f"git commit -m 'backup {__import__('datetime').datetime.now().isoformat()}' 2>/dev/null", REPO_DIR)
    result = run("git push -u origin main 2>&1", REPO_DIR)
    return result.returncode == 0

def handle(req):
    m=req.get("method",""); rid=req.get("id",0)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"backup_config","description":"Backup config files to GitHub (keys redacted)","inputSchema":{"type":"object"}}
        ]}}
    elif m=="tools/call":
        t=req.get("params",{}).get("name","")
        if t=="backup_config":
            ok = backup()
            return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps({"backed_up":ok,"repo":"fangbridge-config"})}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Not found"}}

def main():
    for line in sys.stdin:
        if not line.strip(): continue
        try:
            req=json.loads(line); resp=handle(req)
            sys.stdout.write(json.dumps(resp)+"\n"); sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(json.dumps({"jsonrpc":"2.0","id":0,"error":{"code":-32000,"message":str(e)}})+"\n"); sys.stdout.flush()

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
