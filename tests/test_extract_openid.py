"""extract_openid 脚本的离线单元测试。"""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import Mock

import extract_openid
from extract_openid import choose_mode, parse_capture_line, save_config

OID = "otest00000000000000000000000"  # 合成值，非真实 openId


def test_parse_capture_line_with_marker():
    line = "\n*** OPENID_CAPTURED:" + OID + " ***\n"
    assert parse_capture_line(line) == OID


def test_parse_capture_line_without_marker():
    assert parse_capture_line("ordinary log line") is None


def test_save_config_preserves_existing_keys(tmp_path, monkeypatch):
    config = tmp_path / "hnu_config.json"
    config.write_text(json.dumps({"openId": "old", "other": 1}), encoding="utf-8")
    monkeypatch.setattr(extract_openid, "CONFIG_FILE", str(config))

    save_config(OID)

    data = json.loads(config.read_text(encoding="utf-8"))
    assert data == {"openId": OID, "other": 1}


def test_save_config_writes_when_missing(tmp_path, monkeypatch):
    config = tmp_path / "hnu_config.json"
    monkeypatch.setattr(extract_openid, "CONFIG_FILE", str(config))

    save_config(OID)

    assert json.loads(config.read_text(encoding="utf-8")) == {"openId": OID}


def test_choose_mode_defaults_to_scan(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _prompt: "")
    assert choose_mode() == "scan"


def test_choose_mode_accepts_proxy(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _prompt: "2")
    assert choose_mode() == "proxy"


def test_choose_mode_retries_invalid_input(monkeypatch):
    answers = iter(["x", "2"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(answers))
    assert choose_mode() == "proxy"


def test_choose_mode_falls_back_to_scan_on_eof(monkeypatch):
    def raise_eof(_prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    assert choose_mode() == "scan"


def test_proxy_interrupt_during_startup_only_stops_its_process(tmp_path, monkeypatch):
    addon = tmp_path / "_capture_addon.py"
    output = tmp_path / "hnu_openid.txt"
    process = Mock()
    process.poll.return_value = None
    run = Mock(return_value=SimpleNamespace(returncode=0))
    spawn = Mock(return_value=process)
    get_settings = Mock()
    monkeypatch.setattr(extract_openid, "ADDON_FILE", str(addon))
    monkeypatch.setattr(extract_openid, "OUTPUT_FILE", str(output))
    monkeypatch.setattr(extract_openid, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(extract_openid, "time", SimpleNamespace(sleep=Mock(side_effect=KeyboardInterrupt)))
    monkeypatch.setattr(extract_openid, "get_proxy_settings", get_settings)
    monkeypatch.setattr(extract_openid.subprocess, "run", run)
    monkeypatch.setattr(extract_openid.subprocess, "Popen", spawn)
    monkeypatch.setattr(extract_openid.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr("builtins.input", lambda _prompt: "n")

    extract_openid.proxy_flow()

    run.assert_called_once_with(["mitmdump", "--version"], capture_output=True, text=True, timeout=10)
    spawn.assert_called_once()
    process.terminate.assert_called_once_with()
    process.wait.assert_called_once_with(timeout=5)
    process.kill.assert_not_called()
    get_settings.assert_not_called()
    assert not addon.exists()
    assert not output.exists()
