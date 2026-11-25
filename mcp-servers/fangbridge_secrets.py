#!/usr/bin/env python3
"""FangBridge Secrets Loader — carica ~/.deepseek/secrets.env a import.

Ogni server core lo importa all'avvio: le variabili finiscono in
os.environ senza richiedere setup manuale. Il file secrets.env NON è
mai nel repository (vedi secrets.env.example per il template vuoto).
"""
import os

_SECRETS_FILE = os.environ.get("FANGBRIDGE_SECRETS_FILE",
                               os.path.expanduser("~/.deepseek/secrets.env"))


def load_secrets(path: str = None) -> int:
    """Carica KEY=value da path in os.environ. Ritorna il numero di variabili.
    Non sovrascrive variabili già presenti nell'ambiente."""
    p = path or _SECRETS_FILE
    count = 0
    try:
        with open(p) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and value and key not in os.environ:
                    os.environ[key] = value
                    count += 1
    except FileNotFoundError:
        pass  # file non presente: nessun segreto caricato (versione GitHub)
    except Exception:
        pass
    return count


# Auto-load all'import
_LOADED = load_secrets()

if __name__ == "__main__":
    print("secrets caricate: %d (nomi solo, mai valori)" % _LOADED)
    for k in sorted(os.environ):
        if k in ("DEEPSEEK_API_KEY", "GEMINI_API_KEY", "KIMI_API_KEY",
                 "ZHIPU_API_KEY", "LONGCAT_API_KEY", "HUGGINGFACE_TOKEN",
                 "CLOUDFLARE_API_KEY", "CLOUDFLARE_ACCOUNT_ID",
                 "FIREBASE_BROWSER_KEY", "VERTEX_EXPRESS_API_KEY",
                 "GOOGLE_CLOUD_KEY", "GITHUB_TOKEN", "NGROK_AUTHTOKEN",
                 "FANGBRIDGE_SUDO_PASS", "FANGBRIDGE_VAULT_PASS"):
            print("  %-28s presente" % k)
