"""Fase254 Batch C: android hardening, injection negatives, ratchet."""
import json
import os
import stat
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-servers"))

import fangbridge_android as android  # noqa: E402

INJECTIONS = [
    "x; rm -rf /", "x$(id)", "x`id`", "x|id", "x&&id", "x\nid",
    "--help", "-s", "../etc", "a b", "a/b", "", None, 42, True,
]


def _capture(monkeypatch, stdout="", returncode=0):
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        if argv[:2] == ["adb", "devices"]:
            out = "List of devices attached\nABC123\tdevice\n"
        elif argv[:2] == ["kdeconnect-cli", "-a"]:
            out = "kdeid123\n"
        else:
            out = stdout
        if kwargs.get("text"):
            return SimpleNamespace(returncode=returncode, stdout=out,
                                   stderr="")
        return SimpleNamespace(returncode=returncode,
                               stdout=out.encode(), stderr=b"")

    monkeypatch.setattr(android.subprocess, "run", fake_run)
    return calls


def test_no_remote_shell_tool():
    names = [t[0] for t in android.TOOLS]
    assert "android_shell" not in names
    assert len(names) == 23  # was 24
    resp = android.handle({"method": "tools/call", "id": 1, "params": {
        "name": "android_shell", "arguments": {"cmd": "id"}}})
    assert "unknown tool" in resp["result"]["content"][0]["text"]
    src = (ROOT / "mcp-servers/fangbridge_android.py").read_text()
    assert "cmd.split" not in src
    assert "shell=True" not in src
    assert "os.system" not in src and "os.popen" not in src
    assert 'f"shell' not in src and "shell {" not in src
    assert "| grep" not in src


def test_coordinate_and_type_injection_rejected(monkeypatch):
    calls = _capture(monkeypatch)
    for bad in [b for b in INJECTIONS if b != 42] + [-1, 10001, 1.5]:
        assert "error" in android.android_tap(bad, 10), bad
        assert "error" in android.android_swipe(0, 0, bad, 1), bad
    assert "error" in android.android_swipe(0, 0, 1, 1, ms=0)
    assert "error" in android.android_swipe(0, 0, 1, 1, ms="5;id")
    for bad in ("hi;id", "hi$(id)", "hi`id`", "a|b", "a&b", "a'b",
                'a"b', "a\\b", "a\nb", "", "x" * 501, None, 42):
        assert "error" in android.android_type(bad), bad
    assert calls == []  # rejected before any subprocess


def test_tap_type_apps_fixed_argv(monkeypatch):
    calls = _capture(
        monkeypatch,
        stdout="package:com.example.app\npackage:org.other.tool\n"
               "package:bad;id\n")
    assert android.android_tap(10, 20)["ok"] is True
    assert calls[-1][0] == ["adb", "-s", "ABC123", "shell", "input",
                            "tap", "10", "20"]
    assert android.android_type("ciao mondo")["ok"] is True
    assert calls[-1][0][-1] == "ciao%smondo"
    out = android.android_apps("example")
    assert out == {"packages": ["com.example.app"], "count": 1}
    assert calls[-1][0] == ["adb", "-s", "ABC123", "shell", "pm",
                            "list", "packages"]
    for argv, kwargs in calls:
        assert isinstance(argv, list) and "shell" not in kwargs
        assert all(";" not in part and "|" not in part for part in argv)


def test_package_filter_and_device_validation(monkeypatch):
    calls = _capture(monkeypatch)
    for bad in ("x;id", "x|grep", "$(id)", "a b", "a/b", None, 42):
        if bad is None:
            continue  # None = no filter, by design
        assert "error" in android.android_apps(bad), bad
    for bad in ("-s", "x;id", "../x", "a b", "OTHER999"):
        assert "error" in android.android_tap(1, 1, device=bad), bad
    # only the adb-devices probes ran; no device command with bad input
    assert all(argv[:2] == ["adb", "devices"] for argv, _ in calls)


def test_multiple_adb_devices_fail_closed(monkeypatch):
    def fake_run(argv, **kwargs):
        return SimpleNamespace(
            returncode=0, stderr="",
            stdout="List of devices attached\nAAA\tdevice\n"
                   "BBB\tdevice\n")
    monkeypatch.setattr(android.subprocess, "run", fake_run)
    out = android.android_tap(1, 1)
    assert "multiple" in out["error"] and out["devices"] == ["AAA", "BBB"]
    # explicit validated choice resolves the ambiguity
    assert android.android_tap(1, 1, device="BBB")["ok"] is True


def test_kde_validation_and_option_value_argv(monkeypatch):
    calls = _capture(monkeypatch)
    assert "error" in android.phone_sms("hi", "123;id")
    assert "error" in android.phone_sms("hi", "--help")
    assert "error" in android.phone_sms("", "+391234567890")
    assert "error" in android.phone_execute("x;id")
    assert "error" in android.phone_execute("--lock")
    assert "error" in android.phone_ring(device="x;id")
    assert calls == []
    out = android.phone_sms("-hello; $(id)", "+39 123 4567890")
    assert out["sent"] is True
    argv = calls[-1][0]
    assert argv[0] == "kdeconnect-cli"
    assert argv[1] == "--device=kdeid123"
    # message is one --option=value argv: cannot become an option,
    # and no shell ever sees it
    assert argv[2] == "--send-sms=-hello; $(id)"
    assert argv[3] == "--destination=+39 123 4567890"
    assert all("shell" not in kwargs for _, kwargs in calls)


def test_share_url_path_traversal_and_sensitive(monkeypatch, tmp_path):
    calls = _capture(monkeypatch)
    monkeypatch.setattr(android.Path, "home",
                        classmethod(lambda cls: tmp_path))
    (tmp_path / "ok.txt").write_text("x")
    (tmp_path / ".ssh").mkdir()
    (tmp_path / ".ssh" / "id_ed25519").write_text("x")
    assert "error" in android.phone_share("https://user:pw@example.com/")
    assert "error" in android.phone_share("https://exa mple.com/")
    assert "error" in android.phone_share("/etc/passwd")
    assert "error" in android.phone_share(str(tmp_path / ".ssh"
                                              / "id_ed25519"))
    assert "error" in android.phone_share("~/../etc/passwd")
    assert "error" in android.phone_share("x" * 2001)
    assert calls == []
    assert android.phone_share(str(tmp_path / "ok.txt"))["shared"]
    assert calls[-1][0][-1].startswith("--share=")
    assert android.phone_share("https://example.com/a?b=1")["shared"]


def test_bluetooth_mac_validation(monkeypatch):
    calls = _capture(monkeypatch, stdout="Device AA:BB (public)\n")
    for bad in ("AA:BB;id", "--help", "ZZ:BB:CC:DD:EE:FF", "a b", 42):
        assert "error" in android.bluetooth_info(bad), bad
    assert calls == []
    android.bluetooth_info("aa:bb:cc:dd:ee:ff")
    assert calls[-1][0] == ["bluetoothctl", "info",
                            "AA:BB:CC:DD:EE:FF"]


def test_backup_path_traversal_rejected(monkeypatch):
    calls = _capture(monkeypatch)
    for bad in ("/sdcard/../etc", "/data/data", "/sdcard/x;id",
                "/sdcard/$(id)", "/sdcard//DCIM", "sdcard/DCIM",
                "/sdcard/-rf", "/storage/emulated/0/../../etc",
                "", None, 42, "/sdcard/a\\b", "/sdcard/a|b"):
        assert "error" in android.phone_backup(bad), bad
    assert android._valid_remote_path("/sdcard/") == "/sdcard/"
    assert android._valid_remote_path("/sdcard/DCIM/Camera") == \
        "/sdcard/DCIM/Camera"
    assert calls == []


def test_syncthing_absent_key_declared_cli_fallback(monkeypatch):
    monkeypatch.delenv("SYNCTHING_API_KEY", raising=False)
    monkeypatch.setattr(android, "_SECRETS_FILE",
                        Path("/nonexistent/secrets.env"))
    calls = _capture(monkeypatch, stdout="syncthing status ok")
    out = android.sync_status()
    assert out["rest"] == "skipped_no_api_key"
    assert out["fallback"] == "cli"
    out = android.sync_folders()
    assert out["rest"] == "skipped_no_api_key"
    assert all(argv[0] == "syncthing" for argv, _ in calls)


def test_syncthing_secrets_file_must_be_owner_only(monkeypatch, tmp_path):
    monkeypatch.delenv("SYNCTHING_API_KEY", raising=False)
    secret = tmp_path / "secrets.env"
    secret.write_text("SYNCTHING_API_KEY" + "=file-key-value\n")
    monkeypatch.setattr(android, "_SECRETS_FILE", secret)
    os.chmod(secret, 0o644)
    assert android._syncthing_api_key() == ""  # fail-closed
    os.chmod(secret, 0o600)
    assert android._syncthing_api_key() == "file-key-value"
    link = tmp_path / "link.env"
    link.symlink_to(secret)
    monkeypatch.setattr(android, "_SECRETS_FILE", link)
    assert android._syncthing_api_key() == ""


def test_syncthing_key_never_returned(monkeypatch):
    monkeypatch.setenv("SYNCTHING_API_KEY", "env-key-value")
    _capture(monkeypatch, stdout="ok")
    seen = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, _n=-1):
            return json.dumps({"uptime": 10, "myID": "DEVICEID",
                               "guiAddressUsed": "x"}).encode()

    class FakeOpener:
        def open(self, request, timeout=0):
            seen["header"] = request.headers.get("X-api-key")
            seen["url"] = request.full_url
            return FakeResponse()

    # Fase261: opener without proxy/redirect, not urlopen.
    monkeypatch.setattr(android.urllib.request, "build_opener",
                        lambda *handlers: FakeOpener())
    out = android.sync_status()
    assert out == {"status": "running", "rest": "ok", "uptime": 10}
    assert "env-key-value" not in json.dumps(out)
    assert seen["header"] == "env-key-value"
    assert seen["url"].startswith("http://127.0.0.1:8384/")


def test_screenshot_png_and_modes(monkeypatch, tmp_path):
    monkeypatch.setattr(android.Path, "home",
                        classmethod(lambda cls: tmp_path))
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100

    def fake_run(argv, **kwargs):
        if argv[:2] == ["adb", "devices"]:
            return SimpleNamespace(
                returncode=0, stderr="",
                stdout="List of devices attached\nABC123\tdevice\n")
        assert argv == ["adb", "-s", "ABC123", "exec-out",
                        "screencap", "-p"]
        return SimpleNamespace(returncode=0, stdout=png, stderr=b"")

    monkeypatch.setattr(android.subprocess, "run", fake_run)
    out = android.android_screen()
    saved = Path(out["saved_to"])
    assert saved.read_bytes() == png
    assert stat.S_IMODE(saved.stat().st_mode) == 0o600
    assert stat.S_IMODE(saved.parent.stat().st_mode) == 0o700


def test_adb_sync_script_hardened():
    path = ROOT / "automations/automations/adb-sync.sh"
    if not path.exists():
        return  # automations/ is private-only, excluded from public
    text = path.read_text()
    assert 'adb shell "' not in text
    assert 'adb -s "$SERIAL" shell test -d "$remote"' in text
    assert ".." in text and "allowlist" in text


def test_risk_map_batch_c_counts():
    data = json.loads((ROOT / "config/mcp-risk-map.json").read_text())
    entry = data["modules"]["fangbridge_android.py"]
    assert entry["risk"] == "system"
    assert entry["catalog_status"] == "active"
    assert entry["signals"]["shell_true"] is False
    assert entry["signals"]["sudo"] is False
    assert entry["signals"]["env_secret_names"] == ["SYNCTHING_API_KEY"]
    assert data["counts"]["shell_true_modules"] == 24  # S3 removed two shell=True modules
    assert data["counts"]["sudo_modules"] == 6  # Fase260
    assert data["counts"]["risk"]["system"] == 27
    assert data["ruff_baseline"]["E722"] == 141  # Fase260
    assert data["ruff_baseline"]["S602"] == 57  # Fase260
    assert data["quality_baseline_system"]["ruff_E722"] == 2  # Fase260
    assert data["quality_baseline_system"]["ruff_S602"] == 1  # Fase260
    # Fase254: android fully typed, mypy ratchet only goes down
    assert data["quality_baseline_system"]["mypy_errors"] == 166
    assert data["quality_baseline_system"]["mypy_files_with_errors"] == 15
    assert os.environ.get("FB_BATCH_C") is None  # no live/default switch
