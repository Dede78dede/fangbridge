#!/usr/bin/env python3
"""Build ~/.deepseek/secrets.env dalle fonti esistenti sul PC.

Legge le chiavi già salvate e utilizzate finora:
  - ~/.codewhale/config.toml      (api_key DeepSeek attiva)
  - ~/.deepseek/data/sudo_pass    (password sudo)
  - ~/.deepseek/data/vault_pass   (master password vault)
  - ~/.config/ngrok/ngrok.yml     (authtoken ngrok)
  - ~/Scrivania/key deepseek/*.txt (tutte le chiavi salvate)

Scrive ~/.deepseek/secrets.env (chmod 600). NON stampa mai i valori:
solo nome variabile + esito (OK / skip).
"""
import os, re

OUT = os.path.expanduser("~/.deepseek/secrets.env")
KEYDIR = os.path.expanduser("~/Scrivania/key deepseek")
secrets = {}  # nome -> valore

def extract(path, pattern):
    """Estrae il primo gruppo del pattern dal file. Ritorna '' se assente."""
    try:
        content = open(path, encoding="utf-8", errors="replace").read()
    except Exception:
        return ""
    m = re.search(pattern, content)
    if m:
        return m.group(1).strip().strip('"').strip("'")
    # fallback: prima riga non vuota, senza prefissi comuni
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = re.sub(r'^(api_key|key|token|password)\s*[:=]\s*', '', line, flags=re.I)
        if line and len(line) >= 3:
            return line.strip('"').strip("'")
    return ""

# 1. DeepSeek API key — la config ATTIVA di CodeWhale
v = extract(os.path.expanduser("~/.codewhale/config.toml"),
            r'api_key\s*=\s*"([^"]+)"')
if v:
    secrets["DEEPSEEK_API_KEY"] = v

# 2. Sudo password
v = extract(os.path.expanduser("~/.deepseek/data/sudo_pass"), r'^(.+)$')
if v:
    secrets["FANGBRIDGE_SUDO_PASS"] = v

# 3. Vault master password
v = extract(os.path.expanduser("~/.deepseek/data/vault_pass"), r'^(.+)$')
if v:
    secrets["FANGBRIDGE_VAULT_PASS"] = v

# 4. Ngrok authtoken
v = extract(os.path.expanduser("~/.config/ngrok/ngrok.yml"),
            r'authtoken:\s*(\S+)')
if v:
    secrets["NGROK_AUTHTOKEN"] = v

# 5. Tutte le chiavi in "key deepseek"
NAME_MAP = {
    "github.txt": "GITHUB_TOKEN",
    "gemini-api-key.txt": "GEMINI_API_KEY",
    "kimi-api-key.txt": "KIMI_API_KEY",
    "zhipu-api-key.txt": "ZHIPU_API_KEY",
    "longcat-api-key.txt": "LONGCAT_API_KEY",
    "huggingface-token.txt": "HUGGINGFACE_TOKEN",
    "cloudflare-api-key.txt": "CLOUDFLARE_API_KEY",
    "cloudflare-account-id.txt": "CLOUDFLARE_ACCOUNT_ID",
    "firebase-browser-key.txt": "FIREBASE_BROWSER_KEY",
    "vertex-express-api-key.txt": "VERTEX_EXPRESS_API_KEY",
    "google cloud.txt": "GOOGLE_CLOUD_KEY",
}
if os.path.isdir(KEYDIR):
    for fname, envname in NAME_MAP.items():
        p = os.path.join(KEYDIR, fname)
        if os.path.exists(p):
            v = extract(p, r'^(.+)$')
            if v and len(v) >= 3:
                secrets[envname] = v

# Scrittura atomica (600): temp + chmod + os.replace, mai file parzialmente visibile
import tempfile
os.makedirs(os.path.dirname(OUT), exist_ok=True)
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(OUT), prefix=".secrets.")
try:
    with os.fdopen(fd, "w") as f:
        f.write("# FangBridge secrets — caricati automaticamente a ogni avvio.\n")
        f.write("# MAI commitare questo file. Vedi secrets.env.example nel repo.\n")
        for name in sorted(secrets):
            f.write('%s="%s"\n' % (name, secrets[name]))
    os.chmod(tmp, 0o600)
    os.replace(tmp, OUT)
except Exception:
    try: os.unlink(tmp)
    except Exception: pass
    raise

# Report: solo nomi + esito, mai valori
for name in sorted(secrets):
    print("  %-28s OK (%d chars)" % (name, len(secrets[name])))
print("  %-28s → %s" % ("totale", OUT))
print("  variabili caricate: %d" % len(secrets))
