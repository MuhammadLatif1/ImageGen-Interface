import pytest
from fastapi.testclient import TestClient

from app import create_app
from config import DEFAULTS
from engine import MockEngine


@pytest.fixture
def make_client(tmp_path):
    def make(engine=None):
        cfg = {**DEFAULTS, "output_dir": str(tmp_path / "chiqish rasmlar ў")}
        return TestClient(create_app(cfg, engine or MockEngine(step_delay=0)), base_url="http://127.0.0.1:7860")

    return make
