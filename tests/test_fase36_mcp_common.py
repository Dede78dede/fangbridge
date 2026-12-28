"""Fase 36: test fang_mcp_common (boilerplate MCP condiviso).

Copre build_tools_list (varianti schema), serve() via subprocess
(initialize, ping, tools/list, tools/call, alias, errori JSON-RPC,
isError, timeout, flag CLI) e run_legacy_loop (ping, parse error,
timeout, delega). Solo stdlib, nessun tool reale chiamato.
"""

import json
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "mcp-servers"))

from fang_mcp_common import build_tools_list  # noqa: E402

SERVER = '''
import time
from fang_mcp_common import serve

TOOLS = [
    ("echo", "Echo.", {"text": "string", "n": "integer"}, ["text"]),
    ("boom", "Solleva.", None),
    ("errore", "Dict error.", None),
    ("lento", "Dorme.", None),
]

def handler(name, args):
    if name == "echo":
        return {"echo": args.get("text", ""), "n": args.get("n", 0)}
    if name == "boom":
        raise ValueError("kaboom")
    if name == "errore":
        return {"error": "nope"}
    if name == "lento":
        try:
            time.sleep(5)
        except Exception:
            return {"error": "ingoia timeout"}
        return {"ok": True}
    return {"error": "sconosciuto"}

serve("test-server", "9.9", handler, TOOLS, timeout=0.3,
      aliases={"echo_alias": "echo"})
'''

LEGACY = '''
import time
from fang_mcp_common import run_legacy_loop

def handle(req):
    if req.get("method") == "tools/call":
        time.sleep(5)
        return {"jsonrpc": "2.0", "id": req.get("id"), "result": {"content": []}}
    return {"jsonrpc": "2.0", "id": req.get("id"), "result": {"tools": []}}

run_legacy_loop(handle, name="legacy-test", version="1.0", timeout=0.3)
'''


def _run(code, msgs, args=()):
    payload = ("\n".join(json.dumps(m) for m in msgs) + "\n").encode()
    proc = subprocess.run(
        [sys.executable, "-c", code, *args],
        input=payload,
        capture_output=True,
        cwd=str(pathlib.Path(__file__).resolve().parent.parent / "mcp-servers"),
        timeout=20,
    )
    objs = {}
    for line in proc.stdout.decode(errors="replace").splitlines():
        try:
            obj = json.loads(line)
            objs[obj.get("id")] = obj
        except Exception:
            pass
    return proc, objs


def _call(rid, name, arguments=None):
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments or {}},
    }


# --- build_tools_list ----------------------------------------------------


def test_build_tools_list_legacy_tutti_required():
    tools = build_tools_list([("t", "d", {"a": "string", "b": "integer"})])
    schema = tools[0]["inputSchema"]
    assert schema["properties"] == {
        "a": {"type": "string"},
        "b": {"type": "integer"},
    }
    assert schema["required"] == ["a", "b"]


def test_build_tools_list_required_sottoinsieme_e_vuoto_e_omesso():
    tools = build_tools_list(
        [
            ("a", "d", {"x": "string", "y": "string"}, ["x"]),
            ("b", "d", {}, []),
            ("c", "d", {"x": "string"}, None),
            ("d", "d", None),
        ]
    )
    assert tools[0]["inputSchema"]["required"] == ["x"]
    assert tools[1]["inputSchema"] == {"type": "object", "properties": {}, "required": []}
    assert "required" not in tools[2]["inputSchema"]
    assert tools[3]["inputSchema"] == {"type": "object"}


def test_build_tools_list_schema_dict_e_passthrough():
    entry = {"name": "raw", "description": "d", "inputSchema": {"type": "object"}}
    tools = build_tools_list(
        [
            ("t", "d", {"m": {"type": "string", "enum": ["a", "b"]}}, ["m"]),
            entry,
        ]
    )
    assert tools[0]["inputSchema"]["properties"]["m"]["enum"] == ["a", "b"]
    assert tools[1] is entry


# --- serve() --------------------------------------------------------------


def test_serve_protocollo_ed_errori():
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "ping"},
        {"jsonrpc": "2.0", "id": 4, "method": "resources/list"},
        _call(5, "echo", {"text": "ciao", "n": 2}),
        _call(6, "echo_alias", {"text": "alias"}),
        _call(7, "non_esiste"),
        _call(8, "boom"),
        _call(9, "errore"),
    ]
    _, objs = _run(SERVER, msgs)
    assert objs[1]["result"]["serverInfo"] == {"name": "test-server", "version": "9.9"}
    assert objs[1]["result"]["protocolVersion"] == "2024-11-05"
    assert [t["name"] for t in objs[2]["result"]["tools"]] == [
        "echo", "boom", "errore", "lento",
    ]
    assert objs[3]["result"] == {}
    assert objs[4]["error"]["code"] == -32601
    assert json.loads(objs[5]["result"]["content"][0]["text"]) == {
        "echo": "ciao", "n": 2,
    }
    assert "isError" not in objs[5]["result"]
    assert json.loads(objs[6]["result"]["content"][0]["text"])["echo"] == "alias"
    assert objs[7]["error"]["code"] == -32602
    assert objs[8]["result"]["isError"] is True
    assert "kaboom" in objs[8]["result"]["content"][0]["text"]
    assert objs[9]["result"]["isError"] is True


def test_serve_parse_error_e_invalid_request():
    proc = subprocess.run(
        [sys.executable, "-c", SERVER],
        input=b"{json rotto\n[1,2]\n",
        capture_output=True,
        cwd=str(pathlib.Path(__file__).resolve().parent.parent / "mcp-servers"),
        timeout=20,
    )
    lines = [json.loads(line) for line in proc.stdout.decode().splitlines()]
    assert lines[0]["id"] is None and lines[0]["error"]["code"] == -32700
    assert lines[1]["error"]["code"] == -32600


class TestFase62ParamsNonOggetto(unittest.TestCase):
    def test_params_non_oggetto_non_crasha(self):
        # params array (JSON-RPC positional) → Invalid params, il loop resta vivo.
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": [1, 2]},
            _call(3, "echo", {"text": "dopo"}),
        ]
        proc, objs = _run(SERVER, msgs)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(objs[2]["error"]["code"], -32602)
        self.assertIn("object", objs[2]["error"]["message"])
        # server ancora vivo dopo la richiesta malformata
        self.assertEqual(
            json.loads(objs[3]["result"]["content"][0]["text"])["echo"], "dopo")

    def test_initialize_params_non_oggetto(self):
        # initialize con params array → nessun crash, protocol di default.
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": [9]},
            _call(2, "echo", {"text": "ok"}),
        ]
        proc, objs = _run(SERVER, msgs)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(objs[1]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(
            json.loads(objs[2]["result"]["content"][0]["text"])["echo"], "ok")


def test_serve_timeout_non_ingoia_e_server_responsivo():
    msgs = [_call(1, "lento"), _call(2, "echo", {"text": "dopo"})]
    _, objs = _run(SERVER, msgs)
    assert objs[1]["result"]["isError"] is True
    assert "timeout" in objs[1]["result"]["content"][0]["text"]
    assert json.loads(objs[2]["result"]["content"][0]["text"])["echo"] == "dopo"


def test_serve_flag_cli():
    for flag, atteso in [
        ("--help", "echo"),
        ("--version", "test-server 9.9"),
        ("--list-tools", '"echo"'),
    ]:
        proc, _ = _run(SERVER, [], args=(flag,))
        assert proc.returncode == 0
        assert atteso in proc.stdout.decode()


# --- run_legacy_loop -------------------------------------------------------


def test_legacy_ping_parse_e_delega():
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}},
    ]
    _, objs = _run(LEGACY, msgs)
    assert objs[1]["result"]["serverInfo"]["name"] == "legacy-test"
    assert objs[2]["result"] == {}
    assert objs[3]["result"] == {"tools": []}


def test_legacy_timeout_tools_call():
    _, objs = _run(LEGACY, [_call(1, "qualsiasi")])
    assert objs[1]["result"]["isError"] is True
    assert "timeout" in objs[1]["result"]["content"][0]["text"]
