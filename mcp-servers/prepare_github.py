#!/usr/bin/env python3
"""Prepara ~/workspace/fangbridge/ come snapshot GitHub-safe del progetto.
Copia solo codice e documentazione. Esclude: dati, log, cache, token,
config con chiavi. Rifiuta qualsiasi file che contenga pattern di segreto."""
import os
import re
import shutil

ROOT = os.path.expanduser("~/workspace/fangbridge")
HOME = os.path.expanduser("~")

SECRET_PATTERNS = [
    r'sk-[a-zA-Z0-9]{20,}',
    r'AIza[0-9A-Za-z_-]{30,}',
    r'api_key\s*=\s*"[a-zA-Z0-9]{20,}',
    r'Bearer\s+[a-zA-Z0-9]{20,}',
    r'FANGBRIDGE_VAULT_PASS\s*=\s*"[^"]+"',  # vault password esplicita
]

def has_secret(content: str) -> bool:
    return any(re.search(p, content) for p in SECRET_PATTERNS)

def copy_tree(src_dir, dst_dir, exts=None, skip_names=None):
    skip_names = skip_names or set()
    n = 0
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs
                   if d not in ("__pycache__", ".git", "node_modules")
                   and d not in skip_names]
        rel = os.path.relpath(root, src_dir)
        for f in sorted(files):
            if exts and not any(f.endswith(e) for e in exts):
                continue
            if f in skip_names:
                continue
            src = os.path.join(root, f)
            try:
                content = open(src, encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            if has_secret(content):
                print("  ⛔ ESCLUSO (segreto): %s" % os.path.join(rel, f))
                continue
            dst = os.path.join(dst_dir, rel, f)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
    return n

if os.path.exists(ROOT):
    # Rimuovi SOLO le dir gestite dallo snapshot — preserva .git, README,
    # .gitignore e secrets.env.example nella root del repo
    for sub in ("mcp-servers", "hooks", "src", "automations", "docs"):
        p = os.path.join(ROOT, sub)
        if os.path.exists(p):
            shutil.rmtree(p)
else:
    os.makedirs(ROOT, exist_ok=True)

print("Copia mcp-servers/*.py ...")
n1 = copy_tree(os.path.join(HOME, ".deepseek/mcp-servers"),
               os.path.join(ROOT, "mcp-servers"), exts=(".py",))
print("  %d file" % n1)

print("Copia hooks ...")
n2 = copy_tree(os.path.join(HOME, ".deepseek/hooks"),
               os.path.join(ROOT, "hooks"), exts=(".py", ".sh"))
print("  %d file" % n2)

print("Copia src/fangbridge ...")
n3 = copy_tree(os.path.join(HOME, ".deepseek/src/fangbridge"),
               os.path.join(ROOT, "src/fangbridge"), exts=(".py",))
print("  %d file" % n3)

print("Copia automations ...")
n4 = copy_tree(os.path.join(HOME, ".deepseek/automations"),
               os.path.join(ROOT, "automations"), exts=(".sh",))
print("  %d file" % n4)

print("Copia documentazione ...")
n5 = 0
os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
for f in sorted(os.listdir(os.path.join(HOME, "Desktop"))):
    if f.startswith("FangBridge-") and (f.endswith(".md") or f.endswith(".txt")):
        src = os.path.join(HOME, "Desktop", f)
        content = open(src, encoding="utf-8", errors="replace").read()
        if has_secret(content):
            print("  ⛔ ESCLUSO (segreto): %s" % f)
            continue
        shutil.copy2(src, os.path.join(ROOT, "docs", f))
        n5 += 1
print("  %d file" % n5)

print("\nTotale: %d file in %s" % (n1 + n2 + n3 + n4 + n5, ROOT))
