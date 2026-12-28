"""Fase 37: facciata fang_log JSONL + Task Observer adattato.

Gate roadmap 51: zero segreti/prompt nei log, verificato con payload
canarino in chiavi sensibili, valori, strutture annidate, messaggio
legacy e CLI observer. Observer: log 0600, proposte proposed,
decisione solo operator, subagenti respinti in scrittura, nessuna
auto-modifica (decide non applica).
"""
import json
import os
import pathlib
import stat
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "hooks"))

from fangbridge.utils import fang_log  # noqa: E402

CANARY = "CANARY-SECRET-9f27d1"
CANARY_PROMPT = "CANARY-PROMPT-51ab90 testo utente riservato"


def _dump(record):
    return json.dumps(record, ensure_ascii=False)


class TestFangLog:
    def test_fixed_fields_order_and_slug(self):
        rec = fang_log.build_record("info", "Turn End!", "My Comp", "sess 1",
                                    {"tool_calls": 3})
        assert list(rec)[:5] == ["ts", "level", "event", "component", "session"]
        assert rec["level"] == "INFO" and rec["event"] == "turn_end"
        assert rec["component"] == "my_comp" and rec["session"] == "sess_1"
        assert rec["tool_calls"] == 3 and "T" in rec["ts"]

    def test_fixed_fields_not_overridable(self):
        rec = fang_log.build_record("INFO", "evt", "comp", "",
                                    {"level": "ERROR", "ts": "x", "event": "y"})
        assert rec["level"] == "INFO" and rec["event"] == "evt" and rec["ts"] != "x"

    def test_canary_sensitive_keys_and_prompt(self):
        rec = fang_log.build_record("INFO", "evt", "comp", "", {
            "api_key": CANARY, "prompt": CANARY_PROMPT, "content": CANARY_PROMPT,
            "message": CANARY_PROMPT, "nested": {"token": CANARY, "ok": 1},
            "items": [{"password": CANARY}],
        })
        text = _dump(rec)
        assert CANARY not in text and CANARY_PROMPT not in text
        assert rec["api_key"] == fang_log.REDACTED
        assert rec["nested"] == {"token": fang_log.REDACTED, "ok": 1}

    def test_canary_secret_patterns_in_values(self):
        rec = fang_log.build_record("ERROR", "evt", "comp", "", {
            "detail": f"failed sk-{CANARY} Bearer {CANARY} "
                      f"https://user:{CANARY}@example.invalid/x",
            "input_tokens": 42, "prompt_tokens": 10,
        })
        assert CANARY not in _dump(rec)
        assert rec["input_tokens"] == 42 and rec["prompt_tokens"] == 10

    def test_truncation_and_types(self):
        rec = fang_log.build_record("INFO", "evt", "comp", "",
                                    {"note": "x" * 500, "obj": object()})
        assert len(rec["note"]) <= fang_log.MAX_STR + 1
        assert rec["obj"] == "<object>"

    def test_emit_file_0600_and_level_filter(self, tmp_path, monkeypatch):
        path = tmp_path / "sub" / "log.jsonl"
        monkeypatch.setenv("FANG_LOG_LEVEL", "WARNING")
        assert fang_log.emit(fang_log.build_record("INFO", "a", "c"), path=path) is False
        assert fang_log.emit(fang_log.build_record("ERROR", "b", "c"), path=path) is True
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
        lines = path.read_text().strip().splitlines()
        assert len(lines) == 1 and json.loads(lines[0])["event"] == "b"

    def test_emit_never_raises(self, tmp_path):
        bad = tmp_path / "file"
        bad.write_text("x")
        assert fang_log.emit({"level": "INFO"}, path=bad / "child.jsonl") is False

    def test_logger_api(self, tmp_path):
        path = tmp_path / "l.jsonl"
        log = fang_log.get_logger("gateway", session="s1", path=path)
        log.info("started", port=4201)
        log.error("failed", api_key=CANARY)
        text = path.read_text()
        assert CANARY not in text and '"component": "gateway"' in text


class TestLegacyLoggingShim:
    def test_warning_not_filtered_and_canary_dropped(self, tmp_path, monkeypatch):
        from fangbridge.utils import logging as legacy
        monkeypatch.setattr(legacy, "LOG_DIR", str(tmp_path))
        legacy.init_logger("fase37test")
        legacy.set_level("INFO")
        legacy.set_uuid("sess-37")
        legacy.info(CANARY_PROMPT)          # messaggio libero -> solo slug
        legacy.warn("hand failed", error=f"boom sk-{CANARY}")
        legacy.error("real error")
        legacy.debug("not written at INFO")
        text = (tmp_path / "fase37test.json.log").read_text()
        assert CANARY not in text and CANARY_PROMPT not in text
        levels = [json.loads(line)["level"] for line in text.splitlines()]
        assert levels == ["INFO", "WARNING", "ERROR"]  # filtro non piu' invertito
        stats = legacy.log_stats("fase37test")
        assert stats["entries"] == 3


class TestHooksMigrated:
    def test_audit_preserves_legacy_keys(self, tmp_path, monkeypatch):
        import audit_log
        monkeypatch.setattr(audit_log, "LOG", tmp_path / "audit.jsonl")
        audit_log.audit("L1", "gate", "exec_shell", "deny", "rm-root", "s1")
        rec = json.loads((tmp_path / "audit.jsonl").read_text().strip())
        assert rec["decisione"] == "deny" and rec["tool"] == "exec_shell"
        assert rec["level"] == "WARNING" and rec["component"] == "negation-audit"
        assert rec["session"] == "s1" and rec["event"] == "negation_deny"

    def test_turn_end_telemetry_no_prompt(self, tmp_path, monkeypatch):
        import turn_end_hook
        log = tmp_path / "turn.jsonl"
        monkeypatch.setattr(turn_end_hook, "LOG", str(log))
        turn_end_hook._telemetry({
            "model": "deepseek-v4-pro", "session_id": "s9",
            "usage": {"input_tokens": 100, "output_tokens": 5},
            "prompt": CANARY_PROMPT, "duration_ms": 12,
        })
        text = log.read_text()
        assert CANARY_PROMPT not in text
        rec = json.loads(text.strip())
        assert rec["event"] == "turn_end" and rec["input_tokens"] == 100
        assert rec["component"] == "turn-end-hook" and rec["session"] == "s9"


def _observer(tmp_path, *argv):
    env = dict(os.environ, FANG_TASK_OBSERVER_LOG=str(tmp_path / "obs.jsonl"))
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts/fang-task-observer"), *argv],
        capture_output=True, text=True, env=env, timeout=30)


class TestTaskObserver:
    def test_checkpoint_proposals_and_0600(self, tmp_path):
        r = _observer(tmp_path, "checkpoint", "--phase", "37", "--title", "t",
                      "--commit", "abc1234", "--tests", "9 passed",
                      "--observation", "obs uno",
                      "--actionable", f"migliora x {CANARY}")
        assert r.returncode == 0, r.stderr
        log = tmp_path / "obs.jsonl"
        assert stat.S_IMODE(os.stat(log).st_mode) == 0o600
        text = log.read_text()
        assert CANARY not in text
        rec = json.loads(text.strip())
        assert rec["kind"] == "checkpoint" and rec["event"] == "phase_checkpoint"
        assert rec["proposals"][0]["status"] == "proposed"
        assert rec["proposals"][0]["approved_by"] is None

    def test_subagent_write_rejected(self, tmp_path):
        r = _observer(tmp_path, "checkpoint", "--phase", "37", "--title", "t",
                      "--actor", "subagent")
        assert r.returncode == 2
        assert not (tmp_path / "obs.jsonl").exists()

    def test_decide_only_operator_and_never_applies(self, tmp_path):
        r = _observer(tmp_path, "propose", "--phase", "37", "--text", "idea")
        pid = json.loads(r.stdout)["id"]
        bad = _observer(tmp_path, "decide", "--id", pid,
                        "--decision", "approved", "--by", "Muse")
        assert bad.returncode == 2
        ok = _observer(tmp_path, "decide", "--id", pid,
                       "--decision", "approved", "--by", "operator")
        assert ok.returncode == 0 and json.loads(ok.stdout)["applied"] is False
        unknown = _observer(tmp_path, "decide", "--id", "prop-nope",
                            "--decision", "rejected", "--by", "operator")
        assert unknown.returncode == 2

    def test_stats_ratio(self, tmp_path):
        _observer(tmp_path, "checkpoint", "--phase", "37", "--title", "t",
                  "--observation", "a", "--observation", "b",
                  "--actionable", "c")
        r = _observer(tmp_path, "stats")
        stats = json.loads(r.stdout)
        assert stats["checkpoints"] == 1 and stats["actionable"] == 1
        assert stats["actionable_ratio"] == round(1 / 3, 3)
        assert stats["gate_30pct"] is True
