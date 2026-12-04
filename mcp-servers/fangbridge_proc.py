#!/usr/bin/env python3
"""FangBridge Process — subprocess lifecycle robusto (F1-08).

run_bounded: start_new_session, timeout con TERM poi KILL sul process group,
wait + close pipes, output cap. Previene processi orfani.
"""
import os, signal, subprocess, time

DEFAULT_OUTPUT_CAP = 100_000  # byte

def run_bounded(cmd, timeout=10.0, cwd=None, input_text=None, env=None,
                output_cap=DEFAULT_OUTPUT_CAP):
    """Esegue cmd (lista) con deadline wall-clock e cleanup del process group.

    Ritorna dict: ok, returncode, stdout, stderr, timed_out, elapsed_ms.
    Non solleva TimeoutExpired: segnala timed_out=True e recupera output parziale.
    """
    t0 = time.time()
    kwargs = {}
    if cwd:
        kwargs["cwd"] = cwd
    if env:
        kwargs["env"] = env
    try:
        p = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True,  # process group per kill ricorsivo
            text=True, **kwargs)
    except Exception as e:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(e),
                "timed_out": False, "elapsed_ms": 0}

    timed_out = False
    try:
        out, err = p.communicate(input=input_text, timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        # TERM al gruppo, breve attesa, poi KILL
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGTERM)
        except Exception:
            pass
        try:
            out, err = p.communicate(timeout=2.0)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
            except Exception:
                pass
            out, err = p.communicate()

    rc = p.returncode if p.returncode is not None else -1
    elapsed = int((time.time() - t0) * 1000)
    # output cap + close pipes (communicate già chiude)
    def cap(s):
        s = s or ""
        return s[:output_cap] if len(s) > output_cap else s
    return {"ok": (rc == 0 and not timed_out), "returncode": rc,
            "stdout": cap(out), "stderr": cap(err),
            "timed_out": timed_out, "elapsed_ms": elapsed}


if __name__ == "__main__":
    # smoke test: figlio che ignora SIGTERM viene ucciso col KILL del gruppo
    r = run_bounded(["python3", "-c",
                     "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"],
                    timeout=1.0)
    print(r)
