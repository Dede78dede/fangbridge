#!/usr/bin/env python3
"""
FangBridge Credential Manager — Encrypted credential storage for TUI.
Uses AES-256-GCM with a master password. Credentials encrypted at rest.
TUI can request credentials; they're decrypted in-memory only.
"""

import base64
import hashlib
import hmac
import tempfile
import json
import os
from typing import Optional

CREDS_FILE = os.path.expanduser("~/.deepseek/data/credentials.enc")
MASTER_HASH_FILE = os.path.expanduser("~/.deepseek/data/.master_hash")

# ═══ AES-256-GCM via cryptography library (fallback: Fernet) ═══
try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    HAS_AES = True
except Exception:
    HAS_AES = False


PBKDF2_ITERATIONS = 600000
LEGACY_PBKDF2_ITERATIONS = 100000


def _derive_key(master_password: str, salt: bytes = None, iterations: int = PBKDF2_ITERATIONS) -> tuple:
    """Derive a 256-bit key from master password using PBKDF2."""
    if salt is None:
        salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac(
        "sha256", master_password.encode(), salt, iterations, dklen=32
    )
    return key, salt


def _encrypt(plaintext: str, master_password: str) -> str:
    """Encrypt with AES-256-GCM; fail closed without cryptography AES."""
    if not HAS_AES:
        raise ImportError("Install cryptography: pip install cryptography")
    key, salt = _derive_key(master_password)
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode(), None)
    # fb1:<iterations>:base64(salt+nonce+ciphertext)
    return f"fb1:{PBKDF2_ITERATIONS}:" + base64.b64encode(salt + nonce + ciphertext).decode()


def _decrypt(encrypted: str, master_password: str) -> str:
    """Decrypt fb1 format; legacy bare base64 (100k PBKDF2) still readable."""
    if not HAS_AES:
        raise ImportError("Install cryptography: pip install cryptography")
    iterations = LEGACY_PBKDF2_ITERATIONS
    payload = encrypted.strip()
    if payload.startswith("fb1:"):
        _, iter_s, payload = payload.split(":", 2)
        iterations = int(iter_s)
        if not 100000 <= iterations <= 5000000:
            raise ValueError("invalid PBKDF2 iterations")
    raw = base64.b64decode(payload, validate=True)
    if len(raw) < 16 + 12 + 16:
        raise ValueError("ciphertext too short")
    salt, nonce, ciphertext = raw[:16], raw[16:28], raw[28:]
    key, _ = _derive_key(master_password, salt, iterations)
    return AESGCM(key).decrypt(nonce, ciphertext, None).decode()


def _atomic_write_600(path: str, text: str) -> None:
    """Write owner-only file atomically (temp in same dir + os.replace)."""
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp-")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, path)
        os.chmod(path, 0o600)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ═══ Credential Store ═══
def _load_store(master_password: str) -> dict:
    """Load and decrypt the credential store."""
    if not os.path.exists(CREDS_FILE):
        return {"version": 1, "credentials": {}}

    with open(CREDS_FILE) as f:
        encrypted_data = f.read()

    data = json.loads(_decrypt(encrypted_data, master_password))
    return data


def _save_store(data: dict, master_password: str):
    """Encrypt and save the credential store."""
    encrypted = _encrypt(json.dumps(data), master_password)
    _atomic_write_600(CREDS_FILE, encrypted)


def _verify_master(master_password: str) -> bool:
    """Verify master password against stored hash."""
    if not os.path.exists(MASTER_HASH_FILE):
        # First time: store the hash
        key, salt = _derive_key(master_password)
        _atomic_write_600(MASTER_HASH_FILE, base64.b64encode(salt + key).decode())
        return True

    with open(MASTER_HASH_FILE) as f:
        stored = base64.b64decode(f.read())

    salt, stored_key = stored[:16], stored[16:]
    for iterations in (PBKDF2_ITERATIONS, LEGACY_PBKDF2_ITERATIONS):
        key, _ = _derive_key(master_password, salt, iterations)
        if hmac.compare_digest(key, stored_key):
            return True
    return False


# ═══ Public API ═══
_MASTER_PASSWORD: Optional[str] = None  # In-memory only, never persisted


def init_master(master_password: str) -> dict:
    """Initialize or verify the master password."""
    global _MASTER_PASSWORD
    if _verify_master(master_password):
        _MASTER_PASSWORD = master_password
        return {"ok": True, "message": "Master password verified"}
    return {"ok": False, "error": "Wrong master password"}


def set_credential(service: str, key: str, value: str) -> dict:
    """Store a credential encrypted."""
    if not _MASTER_PASSWORD:
        return {"error": "Call init_master() first"}

    data = _load_store(_MASTER_PASSWORD)
    data["credentials"][service] = {
        "key": key,
        "value": value,
        "ts": __import__("time").time(),
    }
    _save_store(data, _MASTER_PASSWORD)
    return {"stored": True, "service": service}


def get_credential(service: str) -> dict:
    """Retrieve a decrypted credential."""
    if not _MASTER_PASSWORD:
        return {"error": "Call init_master() first"}

    data = _load_store(_MASTER_PASSWORD)
    cred = data.get("credentials", {}).get(service)
    if cred:
        return {"service": service, "key": cred["key"], "value": cred["value"]}
    return {"error": f"No credential for '{service}'"}


def list_services() -> dict:
    """List stored services (no values exposed)."""
    if not _MASTER_PASSWORD:
        return {"error": "Call init_master() first"}

    data = _load_store(_MASTER_PASSWORD)
    services = list(data.get("credentials", {}).keys())
    return {"services": services, "count": len(services)}


def delete_credential(service: str) -> dict:
    """Delete a stored credential."""
    if not _MASTER_PASSWORD:
        return {"error": "Call init_master() first"}

    data = _load_store(_MASTER_PASSWORD)
    if service in data.get("credentials", {}):
        del data["credentials"][service]
        _save_store(data, _MASTER_PASSWORD)
        return {"deleted": True, "service": service}
    return {"error": f"No credential for '{service}'"}


# ═══ MCP Handler ═══
def handle(req: dict) -> dict:
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)

    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "creds_init",
                        "description": "Initialize or verify master password for credential store. Call FIRST.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"master_password": {"type": "string"}},
                            "required": ["master_password"],
                        },
                    },
                    {
                        "name": "creds_set",
                        "description": "Store a credential (API key, token, password) encrypted with AES-256.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "service": {"type": "string"},
                                "key": {"type": "string"},
                                "value": {"type": "string"},
                            },
                            "required": ["service", "key", "value"],
                        },
                    },
                    {
                        "name": "creds_get",
                        "description": "Retrieve a decrypted credential. NEVER expose value in output — use in-memory only.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"service": {"type": "string"}},
                            "required": ["service"],
                        },
                    },
                    {
                        "name": "creds_list",
                        "description": "List stored services (names only, no values).",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                    {
                        "name": "creds_delete",
                        "description": "Delete a stored credential.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"service": {"type": "string"}},
                            "required": ["service"],
                        },
                    },
                ]
            },
        }

    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})

        if t == "creds_init":
            r = init_master(a["master_password"])
        elif t == "creds_set":
            r = set_credential(a["service"], a["key"], a["value"])
        elif t == "creds_get":
            r = get_credential(a["service"])
            # Security: NEVER return the value in structuredContent
            if "value" in r:
                r["_note"] = "VALUE REDACTED — set as env var or use in-memory"
                r["value"] = "***REDACTED***"
        elif t == "creds_list":
            r = list_services()
        elif t == "creds_delete":
            r = delete_credential(a["service"])
        else:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "error": {"code": -32601, "message": "Unknown"},
            }

        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {"content": [{"type": "text", "text": json.dumps(r, indent=2)}]},
        }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
