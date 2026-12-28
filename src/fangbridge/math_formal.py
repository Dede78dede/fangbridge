"""Fase167 — Wolfram/AXLE/SymPy locale governati (doc166/167).

Tre confini, nessuno in core-lite/default:
- Wolfram MCP remoto anonimo: opt-in L3, solo PUBLIC, evaluator solo
  con approvazione operator esplicita, quota non pubblicata (UNKNOWN).
- AXLE Lean HTTP subset: shadow PUBLIC, chiave gratuita operator in
  secrets.env 600 (assente = blocked dichiarato), mai share_url.
- SymPy locale: shadow, CLI one-shot parser AST matematico proprio
  senza eval/import/attributi, subprocess bounded timeout/RAM/output.

Admission deterministica prima di ogni egress: remoto solo PUBLIC,
INTERNAL solo SymPy locale, SECRET sempre negato. Outcome privacy-safe
via outcome_ab (hash task, niente contenuti/query/codice).
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "math-formal.toml"
SECRETS_PATH = Path.home() / ".config" / "fangbridge" / "secrets.env"
WOLFRAM_TOOLS = {"alpha": "WolframAlpha", "context": "WolframContext",
                 "evaluator": "WolframLanguageEvaluator"}
AXLE_TOOLS = ("check", "verify_proof", "extract_decls", "repair_proofs")
SYMPY_OPS = ("simplify", "factor", "expand", "solve", "diff",
             "integrate", "series", "limit")
Transport = Callable[[str, dict[str, Any], dict[str, str], float],
                     tuple[int, dict[str, str], str]]


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    with path.open("rb") as fh:
        return tomllib.load(fh)["math_formal"]


def admission(service: str, data_class: str, *, action: str = "",
              operator_ok: bool = False) -> dict[str, Any]:
    """Decisione deterministica; deny con motivi, mai eccezioni silenziose."""
    reasons: list[str] = []
    if service not in ("wolfram", "axle", "sympy"):
        reasons.append(f"servizio sconosciuto: {service}")
    if data_class not in ("public", "internal", "secret"):
        reasons.append(f"data_class sconosciuta: {data_class}")
    if data_class == "secret":
        reasons.append("SECRET negato ovunque in Fase167")
    if service in ("wolfram", "axle") and data_class != "public":
        reasons.append(f"{service} remoto: solo PUBLIC (egress)")
    if service == "wolfram" and action not in WOLFRAM_TOOLS:
        reasons.append(f"tool Wolfram fuori allowlist: {action}")
    if service == "wolfram" and action == "evaluator" and not operator_ok:
        reasons.append("evaluator Wolfram richiede approvazione operator "
                       "(--operator-ok)")
    if service == "axle" and action not in AXLE_TOOLS:
        reasons.append(f"tool AXLE fuori subset: {action}")
    if service == "sympy" and action not in SYMPY_OPS:
        reasons.append(f"operazione SymPy fuori allowlist: {action}")
    return {"service": service, "action": action,
            "data_class": data_class,
            "decision": "deny" if reasons else "admit",
            "reasons": reasons,
            "quota": "UNKNOWN" if service == "wolfram" else None,
            "core_lite": False, "promotion": "outcome reali, zero "
            "critici, beneficio misurato, gate operator"}


def _http_transport(url: str, payload: dict[str, Any],
                    headers: dict[str, str],
                    timeout: float) -> tuple[int, dict[str, str], str]:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return (resp.status,
                    {k.lower(): v for k, v in resp.headers.items()},
                    resp.read(1_000_000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        return (exc.code,
                {k.lower(): v for k, v in exc.headers.items()},
                exc.read(200_000).decode("utf-8", "replace"))


def _parse_mcp_body(body: str) -> dict[str, Any]:
    body = body.strip()
    if body.startswith("{"):
        return json.loads(body)
    for line in body.splitlines():  # SSE: ultima data: JSON
        if line.startswith("data:"):
            return json.loads(line[5:].strip())
    raise ValueError("risposta MCP non JSON/SSE")


def _cache_path() -> Path:
    env = os.environ.get("FANGBRIDGE_MATH_CACHE")
    if env:
        return Path(env)
    return (Path.home() / ".local/state/fangbridge"
            / "math-formal-cache.json")


def _cache_get(key: str) -> str | None:
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
        val = data.get(key)
        return val if isinstance(val, str) else None
    except Exception:
        return None


def _cache_put(key: str, value: str) -> None:
    try:
        path = _cache_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(path.parent, 0o700)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        data[key] = value
        path.write_text(json.dumps(data), encoding="utf-8")
        os.chmod(path, 0o600)
    except Exception:
        pass  # cache best-effort, mai bloccare la query


def wolfram_query(tool: str, text: str, *, data_class: str = "public",
                  operator_ok: bool = False,
                  transport: Transport = _http_transport,
                  config: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = config or load_config()
    adm = admission("wolfram", data_class, action=tool,
                    operator_ok=operator_ok)
    base = {"service": "wolfram", "tool": tool, "admission": adm,
            "quota": "UNKNOWN", "cached": False}
    if adm["decision"] == "deny":
        return {**base, "ok": False, "error": "; ".join(adm["reasons"])}
    text = text.strip()
    if not text or len(text) > int(cfg["max_query_chars"]):
        return {**base, "ok": False,
                "error": f"query vuota o >{cfg['max_query_chars']} char"}
    key = hashlib.sha256(f"wolfram:{tool}:{text}".encode()).hexdigest()
    hit = _cache_get(key)
    if hit is not None:
        return {**base, "ok": True, "cached": True, "result": hit,
                "latency_ms": 0.0}
    url = str(cfg["wolfram_url"])
    timeout = float(cfg["wolfram_timeout_s"])
    started = time.monotonic()
    try:
        _, headers, _ = transport(url, {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26",
                       "capabilities": {},
                       "clientInfo": {"name": "fangbridge-math",
                                      "version": "167"}}},
            {"Accept": "application/json, text/event-stream"}, timeout)
        session = headers.get("mcp-session-id", "")
        hdrs = {"Accept": "application/json, text/event-stream"}
        if session:
            hdrs["Mcp-Session-Id"] = session
        transport(url, {"jsonrpc": "2.0",
                        "method": "notifications/initialized"}, hdrs,
                  timeout)
        arg = {"alpha": {"query": text}, "context": {"context": text},
               "evaluator": {"code": text,
                             "timeConstraint": timeout}}[tool]
        status, _, body = transport(url, {
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": WOLFRAM_TOOLS[tool],
                       "arguments": arg}}, hdrs, timeout)
        if status != 200:
            return {**base, "ok": False,
                    "error": f"HTTP {status}", "body": body[:500]}
        result = _parse_mcp_body(body).get("result", {})
        texts = [c.get("text", "") for c in result.get("content", [])
                 if isinstance(c, dict) and c.get("type") == "text"]
        out = "\n".join(texts)[:int(cfg["max_output_chars"])]
        if not out or out.startswith("[Error]"):
            return {**base, "ok": False, "error": out[:500] or "vuoto"}
        _cache_put(key, out)
        return {**base, "ok": True, "result": out,
                "latency_ms": round((time.monotonic() - started) * 1000)}
    except Exception as exc:  # rete/timeout: dichiarato, nessun retry
        return {**base, "ok": False,
                "error": f"{type(exc).__name__}: {exc}"[:300],
                "latency_ms": round((time.monotonic() - started) * 1000)}


def _secret_by_name(name: str, path: Path = SECRETS_PATH) -> str | None:
    """Valore solo in memoria processo; mai log/report/argv."""
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(name + "="):
                value = line.split("=", 1)[1].strip().strip('"').strip("'")
                return value or None
    except Exception:
        return None
    return None


def axle_call(tool: str, payload: dict[str, Any], *,
              data_class: str = "public",
              transport: Transport = _http_transport,
              config: dict[str, Any] | None = None,
              secrets_path: Path = SECRETS_PATH) -> dict[str, Any]:
    cfg = config or load_config()
    adm = admission("axle", data_class, action=tool)
    base = {"service": "axle", "tool": tool, "admission": adm,
            "share_url": "vietato: mai richiesto, rimosso se presente"}
    if adm["decision"] == "deny":
        return {**base, "ok": False, "blocked": True,
                "error": "; ".join(adm["reasons"])}
    if "share_url" in payload or "share" in payload:
        return {**base, "ok": False, "blocked": True,
                "error": "share_url vietato in Fase167"}
    code = str(payload.get("content", "")) + str(
        payload.get("formal_statement", ""))
    if len(code) > int(cfg["axle_max_code_chars"]):
        return {**base, "ok": False, "blocked": True,
                "error": f"codice >{cfg['axle_max_code_chars']} char"}
    key = _secret_by_name("AXLE_API_KEY", secrets_path)
    if not key:
        return {**base, "ok": False, "blocked": True,
                "error": "AXLE_API_KEY assente in secrets.env 600: "
                         "registrazione/chiave gratuita operator (doc164/167)"}
    body = {"environment": str(cfg["axle_environment"]),
            "timeout_seconds": float(cfg["axle_timeout_s"]), **payload}
    started = time.monotonic()
    try:
        status, _, raw = transport(
            f"{cfg['axle_base_url']}/api/v1/{tool}", body,
            {"Authorization": f"Bearer {key}"},
            float(cfg["axle_timeout_s"]) + 30)
        data = json.loads(raw) if raw.strip().startswith("{") else {}
        data.pop("share_url", None)
        out = json.dumps(data, sort_keys=True)[:int(
            cfg["max_output_chars"])]
        return {**base, "ok": status == 200 and bool(data.get("okay"))
                        and not data.get("failed_declarations"),
                "http_status": status, "result": out,
                "failed_declarations": data.get("failed_declarations"),
                "latency_ms": round((time.monotonic() - started) * 1000)}
    except Exception as exc:
        return {**base, "ok": False,
                "error": f"{type(exc).__name__}: {exc}"[:300]}


# --- SymPy locale sicuro -------------------------------------------------
_FUNCS = {"sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh",
          "tanh", "exp", "log", "sqrt", "Abs", "factorial", "gamma"}
_CONSTS = {"pi", "E", "I", "oo", "zoo", "nan"}
_RESERVED = {"import", "eval", "exec", "open", "os", "sys", "subprocess",
             "getattr", "globals", "locals", "__import__"}


def _conv_const(sp: Any, node: ast.Constant) -> Any:
    if isinstance(node.value, bool) or not isinstance(
            node.value, (int, float)):
        raise ValueError("costante non numerica")
    if abs(node.value) > 10**12:
        raise ValueError("costante troppo grande")
    return sp.Rational(str(node.value)) \
        if isinstance(node.value, float) else sp.Integer(node.value)


def _conv_name(sp: Any, node: ast.Name) -> Any:
    if node.id in _RESERVED or node.id.startswith("_"):
        raise ValueError(f"nome vietato: {node.id}")
    if node.id in _CONSTS:
        return getattr(sp, node.id)
    if len(node.id) > 12 or not node.id.isalpha():
        raise ValueError(f"simbolo non ammesso: {node.id}")
    return sp.Symbol(node.id)


def _conv_binop(sp: Any, node: ast.BinOp, conv: Callable[..., Any]) -> Any:
    left, right = conv(node.left), conv(node.right)
    if isinstance(node.op, ast.Pow):
        if right.is_number and abs(complex(right)) > 1000:
            raise ValueError("esponente troppo grande")
        if left.is_number and right.is_number and \
                abs(complex(left)) > 1 and abs(complex(right)) > 100:
            raise ValueError("potenza numerica troppo grande")
        return left ** right
    if isinstance(node.op, ast.Add):
        return left + right
    if isinstance(node.op, ast.Sub):
        return left - right
    if isinstance(node.op, ast.Mult):
        return left * right
    if isinstance(node.op, ast.Div):
        return left / right
    return sp.Mod(left, right)


def _conv_call(sp: Any, node: ast.Call, conv: Callable[..., Any]) -> Any:
    assert isinstance(node.func, ast.Name)
    name = node.func.id
    if name not in _FUNCS:
        raise ValueError(f"funzione fuori allowlist: {name}")
    arg = conv(node.args[0])
    if name == "factorial" and arg.is_number and \
            abs(complex(arg)) > 1000:
        raise ValueError("factorial troppo grande")
    func: Callable[..., Any] = getattr(sp, name)
    return func(arg)


def parse_math(expr: str) -> Any:
    """Parser AST matematico: niente eval/import/attributi/subscript."""
    import sympy as sp

    if not expr or len(expr) > 300:
        raise ValueError("espressione vuota o >300 char")
    tree = ast.parse(expr, mode="eval")
    if len(list(ast.walk(tree))) > 120:
        raise ValueError("troppi nodi AST (>120)")

    def conv(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return conv(node.body)
        if isinstance(node, ast.Constant):
            return _conv_const(sp, node)
        if isinstance(node, ast.Name):
            return _conv_name(sp, node)
        if isinstance(node, ast.UnaryOp) and isinstance(
                node.op, (ast.UAdd, ast.USub)):
            val = conv(node.operand)
            return val if isinstance(node.op, ast.UAdd) else -val
        if isinstance(node, ast.BinOp) and isinstance(
                node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div,
                          ast.Pow, ast.Mod)):
            return _conv_binop(sp, node, conv)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and not node.keywords and len(node.args) == 1:
            return _conv_call(sp, node, conv)
        raise ValueError(f"nodo AST vietato: {type(node).__name__}")

    return conv(tree)


def sympy_op(op: str, expr: str, *, var: str = "x", point: str = "0",
             order: int = 6) -> dict[str, Any]:
    import sympy as sp

    if op not in SYMPY_OPS:
        raise ValueError(f"operazione fuori allowlist: {op}")
    if not var.isalpha() or len(var) > 12:
        raise ValueError("variabile non ammessa")
    if op == "series" and not 1 <= order <= 20:
        raise ValueError("order series 1..20")
    value = parse_math(expr)
    symbol = sp.Symbol(var)
    ops: dict[str, Callable[[], Any]] = {
        "simplify": lambda: sp.simplify(value),
        "factor": lambda: sp.factor(value),
        "expand": lambda: sp.expand(value),
        "solve": lambda: sp.solve(value, symbol, dict=False),
        "diff": lambda: sp.diff(value, symbol),
        "integrate": lambda: sp.integrate(value, symbol),
        "series": lambda: sp.series(value, symbol, parse_math(point),
                                    order),
        "limit": lambda: sp.limit(value, symbol, parse_math(point)),
    }
    result = ops[op]()
    text = str(result)
    if len(text) > 8000:
        text = text[:8000] + "…[troncato]"
    return {"op": op, "expr": expr, "var": var, "result": text,
            "latex": sp.latex(result)[:2000]
            if not isinstance(result, list) else None}


def _worker() -> None:  # pragma: no cover - subprocess entry
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    req = json.loads(sys.stdin.read())
    try:
        out = sympy_op(req["op"], req["expr"], var=req.get("var", "x"),
                       point=req.get("point", "0"),
                       order=int(req.get("order", 6)))
        print(json.dumps({"ok": True, **out}))
    except Exception as exc:
        print(json.dumps({"ok": False,
                          "error": f"{type(exc).__name__}: {exc}"[:300]}))


def sympy_run(op: str, expr: str, *, var: str = "x", point: str = "0",
              order: int = 6, data_class: str = "internal",
              timeout: float = 10.0) -> dict[str, Any]:
    adm = admission("sympy", data_class, action=op)
    base = {"service": "sympy", "tool": op, "admission": adm}
    if adm["decision"] == "deny":
        return {**base, "ok": False, "error": "; ".join(adm["reasons"])}
    started = time.monotonic()
    env = {k: v for k, v in os.environ.items()
           if not any(s in k.upper() for s in
                      ("KEY", "TOKEN", "SECRET", "PASSWORD", "AUTH"))}
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "fangbridge.math_formal", "--worker"],
            input=json.dumps({"op": op, "expr": expr, "var": var,
                              "point": point, "order": order}),
            capture_output=True, text=True, timeout=timeout,
            cwd=ROOT, env={**env, "PYTHONPATH": str(ROOT / "src")})
        out = json.loads(proc.stdout.strip().splitlines()[-1])
        rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        return {**base, **out,
                "latency_ms": round((time.monotonic() - started) * 1000),
                "child_maxrss_mb": round(rss / 1024, 1)}
    except subprocess.TimeoutExpired:
        return {**base, "ok": False,
                "error": f"timeout {timeout}s (outcome_unknown, no retry)"}
    except Exception as exc:
        return {**base, "ok": False,
                "error": f"{type(exc).__name__}: {exc}"[:300]}


def plan() -> dict[str, Any]:
    cfg = load_config()
    return {"config": cfg,
            "admissions": [admission("wolfram", "public", action="alpha"),
                           admission("wolfram", "public",
                                     action="evaluator"),
                           admission("axle", "public", action="check"),
                           admission("sympy", "internal",
                                     action="simplify"),
                           admission("wolfram", "internal",
                                     action="alpha")],
            "axle_key_present": bool(_secret_by_name("AXLE_API_KEY")),
            "core_lite": False}


if __name__ == "__main__":  # pragma: no cover
    if "--worker" in sys.argv:
        _worker()
