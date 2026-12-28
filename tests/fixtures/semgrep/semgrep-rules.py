"""Fixture sintetica Fase78 per semgrep --test (mai eseguita).

Pattern pericolosi solo come testo di test annotato ruleid/ok.
"""
import hashlib
import os
import pickle
import subprocess

import requests
import yaml


def casi_sintetici(cur, data, text):
    # ruleid: fangbridge-shell-true
    subprocess.run("echo sintetico", shell=True, timeout=5)
    # ruleid: fangbridge-shell-true
    os.system("echo sintetico")
    # ok: fangbridge-shell-true
    subprocess.run(["echo", "sintetico"], timeout=5)
    # ruleid: fangbridge-pickle-load
    pickle.loads(data)
    # ruleid: fangbridge-eval-exec
    eval(text)
    # ruleid: fangbridge-yaml-unsafe-load
    yaml.load(text)
    # ok: fangbridge-yaml-unsafe-load
    yaml.safe_load(text)
    # ruleid: fangbridge-requests-verify-false
    requests.get("https://example.invalid", verify=False, timeout=5)
    # ok: fangbridge-requests-verify-false
    requests.get("https://example.invalid", timeout=5)
    # ruleid: fangbridge-sql-string-format
    cur.execute("SELECT * FROM t WHERE x = %s" % text)
    # ok: fangbridge-sql-string-format
    cur.execute("SELECT * FROM t WHERE x = ?", (text,))
    # ruleid: fangbridge-weak-hash
    hashlib.md5(data)
    # ok: fangbridge-weak-hash
    hashlib.sha256(data)
    # ruleid: fangbridge-subprocess-no-timeout
    subprocess.run(["echo", "sintetico"])
    # ok: fangbridge-subprocess-no-timeout
    subprocess.run(["echo", "sintetico"], timeout=5)
