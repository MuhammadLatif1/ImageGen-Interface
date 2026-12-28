import pytest
from fastapi.testclient import TestClient

from app import create_app
from config import DEFAULTS
from engine import MockEngine
from library import ModelLibrary


@pytest.fixture
def home(tmp_path):
    (tmp_path / "home").mkdir()
    return tmp_path / "home"


@pytest.fixture
def make_library(tmp_path, home, monkeypatch):
    """A library that only ever sees the fake home folder."""
    for name in ("HF_HOME", "OLLAMA_MODELS"):
        monkeypatch.delenv(name, raising=False)

    def make(**options):
        return ModelLibrary(tmp_path / "data", home=home, drives=[], ollama_url="http://127.0.0.1:9", **options)

    return make


@pytest.fixture
def make_client(tmp_path, make_library):
    def make(engine=None, library=None, chat=None):
        cfg = {**DEFAULTS, "data_dir": str(tmp_path / "data"), "ollama_url": "http://127.0.0.1:9",
               "lmstudio_url": "http://127.0.0.1:9", "output_dir": str(tmp_path / "chiqish rasmlar ў")}
        library = library or make_library()
        app = create_app(cfg, engine or MockEngine(step_delay=0), library, chat)
        return TestClient(app, base_url="http://127.0.0.1:7860")

    return make
