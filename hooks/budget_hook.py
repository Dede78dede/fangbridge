#!/usr/bin/env python3
"""Fase77/82/184 hook budget TUI: soft, mai stop alla chat operator.

turn_end: usage cumulativo -> delta ledger, alert/checkpoint a soglia
soft interattiva (config, default 250k miss). message_submit: warn
70/90/100% con checkpoint e auto-compact, continuando la STESSA
sessione: mai chiedere nuova chat/sessione fresca. Il cap duro resta
solo wrapper headless Muse. Fail-open, no prompt/segreti.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def handle(payload: dict, now=None) -> dict | None:
    from fangbridge.budget_policy import (BudgetLedger, cost_time_gate,
                                          extract_usage, load_policy,
                                          make_plan, write_alert,
                                          write_checkpoint)
    policy = load_policy()
    cap = int(policy.get("interactive_session_cache_miss_cap", 250000))
    session = str(payload.get("session_id") or payload.get("session")
                  or "interactive")
    phase = f"interactive:{session[:64]}"
    ledger = BudgetLedger(policy["ledger_path"])
    try:
        totals = ledger.phase_totals(phase)
        usage = extract_usage(payload)
        if usage:
            plan = make_plan(policy, phase=phase, prompt="interactive",
                             task_class="execute", data_class="internal",
                             used_cache_miss=totals["cache_miss"],
                             cap_override=cap)
            totals = ledger.record_cumulative(
                phase=phase, session=session, task_class="interactive",
                data_class="internal",
                provider=str(payload.get("provider") or "codewhale"),
                model=str(payload.get("model") or "default"),
                usage=usage, outcome="turn_end")
            write_alert(policy, plan, totals)
            # Fase94 checkpoint automatico dinamico a 70/90/100%.
            for pct in (70, 90, 100):
                if totals["cache_miss"] >= int(cap * pct / 100):
                    write_checkpoint(
                        policy, plan, prompt="interactive",
                        outcome=f"budget_checkpoint_{pct}",
                        totals=totals)
            return None
        text = str(payload.get("text") or "")
        gate = cost_time_gate(
            policy, provider=str(payload.get("provider") or "deepseek"),
            model=str(payload.get("model") or "deepseek-v4-pro"), now=now)
        if gate["reasons"]:
            text += "\n\n[" + " | ".join(gate["reasons"]) + \
                ". Preferisci free public/Flash fuori peak o rimanda; " \
                "override solo operator.]"
        used = totals["cache_miss"]
        # Fase184: nessuna soglia interrompe la chat o chiede nuova
        # sessione. Checkpoint + auto-compact, si continua qui.
        if used >= cap:
            return {"text": text + "\n\n[Budget soft 100%: cache-miss "
                    f"{used}/{cap}. Checkpoint automatico e auto-compact; "
                    "continua normalmente in questa stessa sessione, "
                    "output mirati, mai chiedere nuova chat.]"}
        if used >= int(cap * 0.90):
            return {"text": text + "\n\n[Budget warn 90%: cache-miss "
                    f"{used}/{cap}. Checkpoint automatico; continua in "
                    "questa sessione, evita solo output enormi.]"}
        if used >= int(cap * 0.70):
            return {"text": text + "\n\n[Budget warn: cache-miss "
                    f"{used}/{cap}. Output mirati, continua in sessione.]"}
        return {"text": text} if gate["reasons"] else None
    finally:
        ledger.close()


def main() -> None:
    try:
        from fangbridge.hook_runtime import read_stdin_json
        payload = read_stdin_json()
        out = handle(payload if isinstance(payload, dict) else {})
        if out:
            print(json.dumps(out))
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
