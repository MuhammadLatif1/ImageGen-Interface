import json

import pytest

import config


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    for name in ("IMAGEGEN_MOCK", "TRYON_MOCK"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("IMAGEGEN_CONFIG", str(tmp_path / "config.json"))


def test_user_config_overrides_repo_config(tmp_path):
    (tmp_path / "config.json").write_text(json.dumps({"steps": 12}), encoding="utf-8-sig")
    cfg = config.load_config()
    assert cfg["steps"] == 12 and cfg["port"] == 7860
    assert cfg["output_dir"] == str(config.ROOT / "outputs")


@pytest.mark.parametrize("name", ["IMAGEGEN_MOCK", "TRYON_MOCK"])
def test_mock_flag_and_old_alias(monkeypatch, name):
    assert config.load_config()["mock"] is False
    monkeypatch.setenv(name, "1")
    assert config.load_config()["mock"] is True


def test_new_flag_wins_over_alias(monkeypatch):
    monkeypatch.setenv("TRYON_MOCK", "1")
    monkeypatch.setenv("IMAGEGEN_MOCK", "0")
    assert config.load_config()["mock"] is False
