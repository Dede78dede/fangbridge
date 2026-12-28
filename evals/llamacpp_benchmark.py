#!/usr/bin/env python3
"""Fase 46: benchmark micro-task llama.cpp vs Ollama, stessi pesi.

Stdlib-only, offline, sequenza singola. Default: dry-run (valida dataset
e scoring, nessuna chiamata a modelli). Con --run esegue, in sequenza:
1. Ollama locale (127.0.0.1:11434), modello gia' presente, keep_alive
   breve e unload finale; si ferma al primo rifiuto memory-guard
   (stessa causa per i task restanti, dichiarato nel risultato).
2. llama-server effimero su 127.0.0.1 (porta configurabile) con il
   GGUF degli stessi pesi (blob Ollama), ucciso sempre a fine run.

Nessun download, nessun demone persistente, nessun segreto. Il gate di
promozione e' dichiarato nel dataset: se non passa, nessuna
integrazione runtime (vedi docs/66 e ADR 0015).
"""
import argparse
import json
import os
import signal
import statistics
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

DATASET = Path(__file__).with_name("llamacpp_microtasks.json")
OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_LLAMA_SERVER = "/usr/bin/llama-server"


def load_dataset(path=DATASET):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    assert doc["schema"] == "fangbridge-llamacpp-microtasks/1"
    ids = [t["id"] for t in doc["tasks"]]
    assert len(ids) == len(set(ids)) and ids
    for task in doc["tasks"]:
        assert task["prompt"].strip() and task["expected_any"]
    return doc


def _norm(text):
    text = unicodedata.normalize("NFKD", (text or "").strip().lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def score(content, expected_any):
    """True se una risposta attesa compare (normalizzata) nell'output."""
    normalized = _norm(content)
    return any(_norm(expected) in normalized for expected in expected_any)


def summarize(records):
    executed = [r for r in records if not r.get("error")]
    latencies = [r["latency_s"] for r in executed]
    warm = latencies[1:] if len(latencies) > 1 else latencies
    return {
        "tasks_total": len(records),
        "executed": len(executed),
        "correct": sum(1 for r in records if r.get("ok")),
        "median_latency_s": round(statistics.median(latencies), 2)
        if latencies else None,
        "median_warm_latency_s": round(statistics.median(warm), 2)
        if warm else None,
        "total_latency_s": round(sum(latencies), 2) if latencies else None,
    }


def evaluate_gate(ollama_records, llama_records, llama_hwm_mb=None,
                  ollama_required_mb=None, n_tasks=8):
    """Gate promozione Fase 46: tutti i criteri, altrimenti scarto."""
    ollama = summarize(ollama_records)
    llama = summarize(llama_records)
    reasons = []
    if ollama["executed"] != n_tasks or llama["executed"] != n_tasks:
        reasons.append("entrambi i runtime devono eseguire tutti i task")
    if llama["correct"] < 7 or llama["correct"] < ollama["correct"]:
        reasons.append("accuratezza llama < 7/8 o < Ollama")
    median = llama["median_warm_latency_s"]
    if median is None or median > 5.0:
        reasons.append("latenza mediana warm llama > 5 s/task")
    if (median is not None and ollama["median_warm_latency_s"] is not None
            and median >= ollama["median_warm_latency_s"]):
        reasons.append("latenza llama non sotto Ollama")
    if (llama_hwm_mb is not None and ollama_required_mb is not None
            and llama_hwm_mb >= ollama_required_mb):
        reasons.append("RAM picco llama non sotto requisito Ollama")
    return {"passed": not reasons, "reasons": reasons,
            "ollama": ollama, "llama": llama}


def _mem_available_mb():
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable"):
                return int(line.split()[1]) // 1024
    except OSError:
        pass
    return None


def _proc_mb(pid, field):
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith(field):
                return int(line.split()[1]) // 1024
    except OSError:
        pass
    return None


def _post(url, payload, timeout):
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    start = time.time()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return round(time.time() - start, 2), json.loads(
                response.read().decode()), None
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")[:300]
        return round(time.time() - start, 2), None, f"HTTP {exc.code}: {body}"
    except Exception as exc:  # timeout/connessione: registrato, non nascosto
        return round(time.time() - start, 2), None, f"{type(exc).__name__}: {exc}"


def run_ollama(tasks, model, settings, timeout):
    records = []
    for task in tasks:
        latency, resp, error = _post(
            OLLAMA_URL + "/api/chat",
            {"model": model, "stream": False, "keep_alive": "30s",
             "options": {"temperature": settings["temperature"],
                         "seed": settings["seed"],
                         "num_ctx": settings["ctx"],
                         "num_predict": settings["max_tokens"]},
             "messages": [{"role": "user", "content": task["prompt"]}]},
            timeout)
        content = ""
        if resp:
            content = (resp.get("message") or {}).get("content", "")
            error = error or resp.get("error")
        records.append({
            "task": task["id"], "latency_s": latency,
            "content": content.strip()[:120],
            "ok": score(content, task["expected_any"]), "error": error,
            "eval_count": (resp or {}).get("eval_count"),
            "load_duration_ns": (resp or {}).get("load_duration")})
        if error and "more system memory" in str(error):
            break  # memory-guard: stessa causa per i restanti, dichiarato
    _post(OLLAMA_URL + "/api/generate",
          {"model": model, "keep_alive": 0}, 30)  # unload sempre
    return records


def _wait_ready(proc, port, timeout):
    start = time.time()
    ready = False
    while time.time() - start < timeout:
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/health", timeout=3) as resp:
                if resp.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(2)
    return ready, round(time.time() - start, 2)


def _llama_task(task, settings, timeout, port, pid):
    latency, resp, error = _post(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        {"model": "local-gguf", "temperature": settings["temperature"],
         "seed": settings["seed"], "max_tokens": settings["max_tokens"],
         "messages": [{"role": "user", "content": task["prompt"]}]},
        timeout)
    content = ""
    if resp and resp.get("choices"):
        content = resp["choices"][0].get("message", {}).get("content", "")
    return {"task": task["id"], "latency_s": latency,
            "content": content.strip()[:120],
            "ok": score(content, task["expected_any"]), "error": error,
            "usage": (resp or {}).get("usage"),
            "timings": (resp or {}).get("timings"),
            "rss_mb": _proc_mb(pid, "VmRSS"),
            "hwm_mb": _proc_mb(pid, "VmHWM"),
            "mem_available_mb": _mem_available_mb()}


def run_llama(tasks, gguf, settings, timeout, port, binary):
    if not Path(gguf).is_file():
        return [], {"ready": False, "error": f"GGUF assente: {gguf}"}
    if not Path(binary).is_file():
        return [], {"ready": False, "error": f"llama-server assente: {binary}"}
    proc = subprocess.Popen(
        ["nice", "-n", "10", binary, "-m", str(gguf),
         "-c", str(settings["ctx"]), "-t", str(settings["threads_llama"]),
         "--parallel", "1", "--host", "127.0.0.1", "--port", str(port),
         "--log-disable"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env={**os.environ, "HOME": os.environ.get("HOME", "/tmp")})
    records, meta = [], {"ready": False, "pid": proc.pid}
    try:
        meta["ready"], meta["load_s"] = _wait_ready(proc, port, timeout)
        if meta["ready"]:
            records = [_llama_task(task, settings, timeout, port, proc.pid)
                       for task in tasks]
        meta["hwm_mb"] = _proc_mb(proc.pid, "VmHWM")
    finally:
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
    return records, meta


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true",
                        help="esegue davvero i modelli (sequenza singola)")
    parser.add_argument("--ollama-model", default="qwen2.5:0.5b")
    parser.add_argument("--gguf", default="",
                        help="GGUF stessi pesi (blob Ollama), richiesto con --run")
    parser.add_argument("--llama-server", default=DEFAULT_LLAMA_SERVER)
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--output", default="")
    args = parser.parse_args(argv)
    doc = load_dataset()
    if not args.run:
        result = {"mode": "dry-run", "tasks": len(doc["tasks"]),
                  "gate": doc["gate_promotion"],
                  "scoring_selftest": all(
                      score(task["expected_any"][0], task["expected_any"])
                      for task in doc["tasks"])}
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0
    if not args.gguf:
        parser.error("--gguf richiesto con --run (nessun download automatico)")
    settings = doc["settings"]
    result = {"mode": "run", "mem_available_mb_start": _mem_available_mb()}
    result["ollama"] = run_ollama(doc["tasks"], args.ollama_model,
                                  settings, args.timeout)
    time.sleep(2)
    result["mem_available_mb_before_llama"] = _mem_available_mb()
    result["llama"], result["llama_meta"] = run_llama(
        doc["tasks"], args.gguf, settings, args.timeout,
        args.port, args.llama_server)
    result["mem_available_mb_end"] = _mem_available_mb()
    result["gate"] = evaluate_gate(
        result["ollama"], result["llama"],
        llama_hwm_mb=result["llama_meta"].get("hwm_mb"),
        n_tasks=len(doc["tasks"]))
    text = json.dumps(result, ensure_ascii=False, indent=1)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if result["gate"]["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
