#!/usr/bin/env python3
"""FangBridge Dashboard Server — serves dashboard.html on port 4203."""
import http.server, os, sys

PORT = 4203
DIR = os.path.expanduser("~/.deepseek/data")

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIR, **kwargs)

print(f"Dashboard: http://localhost:{PORT}")
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
