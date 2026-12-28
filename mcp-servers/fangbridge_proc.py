#!/usr/bin/env python3
"""Bounded subprocess runner: monotonic deadline, streaming output cap,
process-group TERM/KILL and reap in every branch (vNext R2)."""
import os, selectors, signal, subprocess, time
DEFAULT_OUTPUT_CAP = 100_000

def _kill_group(p, sig):
    try: os.killpg(os.getpgid(p.pid), sig)
    except Exception: pass

def run_bounded(cmd, timeout=10.0, cwd=None, input_text=None, env=None,
                output_cap=DEFAULT_OUTPUT_CAP, grace=1.0):
    t0 = time.monotonic(); deadline = t0 + max(0.01, float(timeout))
    cap = max(0, int(output_cap))
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, cwd=cwd, env=env, start_new_session=True)
    except Exception as e:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(e),
                "timed_out": False, "output_limited": False,
                "stdout_truncated": False, "stderr_truncated": False,
                "elapsed_ms": int((time.monotonic()-t0)*1000)}
    data = (input_text or "").encode(); offset = 0
    bufs = {p.stdout: bytearray(), p.stderr: bytearray()}
    trunc = {p.stdout: False, p.stderr: False}
    sel = selectors.DefaultSelector()
    for f in bufs: os.set_blocking(f.fileno(), False); sel.register(f, selectors.EVENT_READ)
    if data:
        os.set_blocking(p.stdin.fileno(), False); sel.register(p.stdin, selectors.EVENT_WRITE)
    else:
        p.stdin.close()
    timed_out = output_limited = False; kill_at = None
    try:
        while sel.get_map() or p.poll() is None:
            now = time.monotonic()
            if not timed_out and not output_limited and now >= deadline:
                timed_out = True; _kill_group(p, signal.SIGTERM); kill_at = now + grace
            if kill_at is not None and now >= kill_at and p.poll() is None:
                _kill_group(p, signal.SIGKILL); kill_at = None
            if not sel.get_map():
                if p.poll() is not None: break
                time.sleep(min(0.02, max(0.001, deadline-now))); continue
            for key, _ in sel.select(timeout=0.02):
                f = key.fileobj
                if f is p.stdin:
                    try:
                        offset += os.write(f.fileno(), data[offset:offset+65536])
                    except BlockingIOError: pass
                    except BrokenPipeError: offset = len(data)
                    if offset >= len(data):
                        sel.unregister(f); f.close()
                    continue
                try: chunk = os.read(f.fileno(), 65536)
                except BlockingIOError: continue
                if not chunk:
                    sel.unregister(f); continue
                room = cap - len(bufs[f])
                if room > 0: bufs[f].extend(chunk[:room])
                if len(chunk) > room:
                    trunc[f] = True
                    if not output_limited:
                        output_limited = True; _kill_group(p, signal.SIGTERM)
                        kill_at = time.monotonic() + grace
    finally:
        sel.close()
        if p.poll() is None:
            _kill_group(p, signal.SIGKILL)
        rc = p.wait()  # reap always
        for f in (p.stdin, p.stdout, p.stderr):
            try: f.close()
            except Exception: pass
    out = bytes(bufs[p.stdout]).decode(errors="replace")
    err = bytes(bufs[p.stderr]).decode(errors="replace")
    return {"ok": rc == 0 and not timed_out and not output_limited,
            "returncode": rc, "stdout": out, "stderr": err,
            "timed_out": timed_out, "output_limited": output_limited,
            "stdout_truncated": trunc[p.stdout], "stderr_truncated": trunc[p.stderr],
            "elapsed_ms": int((time.monotonic()-t0)*1000)}

if __name__ == "__main__":
    print(run_bounded(["python3", "-c", "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(60)"], timeout=1.0))
