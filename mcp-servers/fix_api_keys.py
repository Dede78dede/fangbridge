#!/usr/bin/env python3
"""Sostituisce API key hardcoded con env var nei 3 file proxy.
Non stampa mai la chiave: solo il nome file e l'esito."""
import os
import re

FILES = ["fangbridge_gateway_proxy.py",
         "fangbridge_gateway_proxy_v2.py",
         "fangbridge_gateway_proxy_v3.py"]

for fn in FILES:
    p = os.path.expanduser("~/.deepseek/mcp-servers/" + fn)
    c = open(p).read()
    fixed = False

    # api_key = "sk-..." -> env var
    c2 = re.sub(r'api_key\s*=\s*"sk-[a-zA-Z0-9]+"',
                'api_key = os.environ.get("DEEPSEEK_API_KEY", "")', c)
    # return "sk-..." -> env var
    c2 = re.sub(r'return\s*"sk-[a-zA-Z0-9]+"',
                'return os.environ.get("DEEPSEEK_API_KEY", "")', c2)

    if c2 != c:
        # ensure import os present
        if not re.search(r'^import os\b', c2, re.M):
            c2 = "import os\n" + c2
        open(p, "w").write(c2)
        fixed = True

    print("%s: %s" % (fn, "FIXED" if fixed else "nessuna chiave trovata"))
