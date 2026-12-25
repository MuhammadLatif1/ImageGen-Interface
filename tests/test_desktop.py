import json
import socket
import sys

import pytest

import config
import desktop


def test_selftest_passes(monkeypatch, tmp_path):
    if sys.platform == "win32":
        pytest.importorskip("webview")
    monkeypatch.setenv("IMAGEGEN_TEST_LOG", str(tmp_path / "log.txt"))
    assert desktop.main(["--selftest"]) == 0
    assert (tmp_path / "log.txt").read_text() == "OK"


def test_failed_check_is_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("IMAGEGEN_TEST_LOG", str(tmp_path / "log.txt"))

    def broken(folder):
        raise AssertionError("nope")

    assert desktop.run_check(broken) == 1
    assert "nope" in (tmp_path / "log.txt").read_text()


def test_busy_port_is_avoided():
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        port = other.getsockname()[1]
        with desktop.listen("127.0.0.1", port) as sock:
            assert sock.getsockname()[1] != port


def test_installed_app_writes_to_user_folders(monkeypatch, tmp_path):
    monkeypatch.setenv("IMAGEGEN_CONFIG", str(tmp_path / "data" / "config.json"))
    monkeypatch.setattr(config, "FROZEN", True)
    monkeypatch.setattr(config, "pictures_dir", lambda: tmp_path / "Pictures")
    cfg = config.load_config()
    assert cfg["output_dir"] == str(tmp_path / "Pictures" / "LocalImageGen")
    assert cfg["workflow_dir"] == str(tmp_path / "data" / "workflows")
    (tmp_path / "data" / "config.json").write_text(json.dumps({"output_dir": str(tmp_path / "mine")}))
    assert config.load_config()["output_dir"] == str(tmp_path / "mine")


def test_idle_browser_mode_ends(monkeypatch, tmp_path):
    monkeypatch.setattr(desktop, "IDLE_SECONDS", 0)
    server = desktop.Server(desktop.check_config(str(tmp_path)))
    server.start()
    server.wait_until_idle()
    server.stop()
    assert not server.thread.is_alive()
